"""FastAPI backend for CampusAssist AI (Student Chat Portal + Professor Admin Portal)."""

from __future__ import annotations

import json
import os
import secrets
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ai.agent import AUTO_RETRAIN_THRESHOLD, CampusAgent
from data import db

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
IS_CLOUD = os.getenv("RENDER", "").lower() == "true"

app = FastAPI(
    title="CampusAssist AI — College Query Chatbot",
    description="Intelligent College Query & Campus Assistant with Student Chat & Professor Admin Portal",
    version="1.0.0",
    docs_url=None if IS_CLOUD else "/docs",
    redoc_url=None if IS_CLOUD else "/redoc",
)

agent = CampusAgent(BASE_DIR)

# In-memory session store with TTL (8 hours) & login brute-force protection
SESSION_TTL_SECONDS = 8 * 3600
MAX_ACTIVE_SESSIONS = 100
ACTIVE_SESSIONS: dict[str, dict[str, Any]] = {}
FAILED_LOGINS: dict[str, list[float]] = defaultdict(list)
LOGIN_WINDOW_SECONDS = 300
MAX_LOGIN_ATTEMPTS = 5


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


# --- Request Schemas ---
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    session_id: str = Field(default="default", min_length=1, max_length=80)
    semester: str | None = Field(default=None, max_length=24)


class FeedbackRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=80)
    query: str = Field(..., min_length=1, max_length=500)
    intent: str | None = Field(default=None, max_length=60)
    feedback_type: str = Field(..., pattern="^(up|down|disambiguation|correction)$")
    corrected_intent: str | None = Field(default=None, max_length=60)


class ResetSessionRequest(BaseModel):
    session_id: str = Field(default="default", min_length=1, max_length=80)


class EligibilityRequest(BaseModel):
    attendance: float = Field(..., ge=0, le=100)
    medical_certificate: bool = False
    fee_cleared: bool = True


class NavigateRequest(BaseModel):
    start: str
    goal: str


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=80)
    password: str = Field(..., min_length=1, max_length=128)


class IntentUpsertRequest(BaseModel):
    tag: str = Field(..., min_length=2, max_length=60)
    category: str = Field(default="General", min_length=2, max_length=40)
    patterns: list[str] = Field(..., min_length=1)
    responses: list[str] = Field(..., min_length=1)
    quick_action: str | None = None


class NoticeCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    content: str = Field(..., min_length=5, max_length=1000)
    category: str = Field(default="General", min_length=2, max_length=40)


class ResolveUnansweredRequest(BaseModel):
    mode: str = Field(..., pattern="^(existing|new)$")
    target_tag: str = Field(..., min_length=2, max_length=60)
    category: str = "General"
    response_text: str | None = None
    retrain_now: bool = True


# --- Auth Helper ---
def _prune_sessions() -> None:
    now = time.time()
    expired = [tok for tok, data in ACTIVE_SESSIONS.items() if data.get("expires_at", 0) < now]
    for tok in expired:
        ACTIVE_SESSIONS.pop(tok, None)


def require_admin(authorization: str | None = Header(default=None)) -> dict[str, str]:
    _prune_sessions()
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Professor authentication required.")
    token = authorization.removeprefix("Bearer ").strip()
    session = ACTIVE_SESSIONS.get(token)
    if not session:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    return {"username": session["username"], "display_name": session["display_name"]}


# --- Health Check (for Render.com & uptime monitoring) ---
@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


# --- Static UI Routes ---
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/")
def serve_landing_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "welcome.html")


@app.get("/chat")
def serve_student_portal() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/admin")
def serve_admin_portal() -> FileResponse:
    return FileResponse(STATIC_DIR / "admin.html")


# --- Public Student & Tool Endpoints ---
@app.get("/api/info")
def get_info() -> dict[str, Any]:
    notices = db.list_notices()
    return {
        "college_name": agent.college_name,
        "model_metrics": agent.classifier.last_metrics,
        "learning_status": agent._learning_snapshot(),
        "locations": agent.navigator.list_locations(),
        "map_snapshot": agent.navigator.get_map_snapshot(),
        "intent_topics": [
            {
                "tag": i["tag"],
                "label": i["tag"].replace("_", " ").title(),
                "category": i.get("category", "General"),
            }
            for i in agent.intents
        ],
        "notices_count": len(notices),
        "notices": notices[:5],
    }


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict[str, Any]:
    return agent.respond(req.message, session_id=req.session_id, semester=req.semester)


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest) -> StreamingResponse:
    def event_stream():
        def emit(event: str, payload: dict[str, Any]) -> str:
            return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"

        yield emit("status", {"step": "Checking conversation context & rules..."})
        result = agent.respond(req.message, session_id=req.session_id, semester=req.semester)
        yield emit("status", {"step": f"Engine: {result.get('module_used', 'CampusAssist AI')}"})

        reply_text = result.get("reply", "")
        tokens = reply_text.split(" ")
        chunk_size = 3
        for idx in range(0, len(tokens), chunk_size):
            piece = " ".join(tokens[idx : idx + chunk_size])
            if idx + chunk_size < len(tokens):
                piece += " "
            yield emit("delta", {"text": piece})
            time.sleep(0.014)

        yield emit("done", result)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/chat/reset")
def reset_chat(req: ResetSessionRequest) -> dict[str, bool]:
    db.reset_chat_session(req.session_id)
    return {"ok": True}


@app.post("/api/feedback")
def submit_feedback(req: FeedbackRequest) -> dict[str, Any]:
    return agent.record_feedback_and_maybe_retrain(
        session_id=req.session_id,
        query=req.query,
        predicted_intent=req.intent,
        feedback_type=req.feedback_type,
        corrected_intent=req.corrected_intent,
    )


@app.get("/api/learning/status")
def learning_status() -> dict[str, Any]:
    summary = db.get_learning_summary(threshold=AUTO_RETRAIN_THRESHOLD)
    summary["is_retraining"] = agent.is_retraining
    summary["model_metrics"] = agent.classifier.last_metrics
    return summary


@app.post("/api/docs/upload")
async def upload_student_doc(
    session_id: str = Form(default="default"),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    raw_bytes = await file.read()
    try:
        doc = agent.rag.ingest_upload(
            filename=file.filename or "document.txt",
            raw_bytes=raw_bytes,
            scope="session",
            session_id=session_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "document": doc}


@app.get("/api/docs")
def get_docs(session_id: str = "default") -> dict[str, Any]:
    return {"documents": db.list_documents(session_id=session_id, include_official=True)}


@app.delete("/api/docs/{doc_id}")
def remove_student_doc(doc_id: int, session_id: str = "default") -> dict[str, bool]:
    if not db.delete_document(doc_id, session_id=session_id, is_admin=False):
        raise HTTPException(status_code=404, detail="Session document not found or cannot be deleted.")
    return {"ok": True}


@app.post("/api/tools/eligibility")
def check_eligibility(req: EligibilityRequest) -> dict[str, Any]:
    return agent.rule_engine.evaluate_exam_eligibility(
        attendance=req.attendance,
        medical_certificate=req.medical_certificate,
        fee_cleared=req.fee_cleared,
    )


@app.post("/api/tools/navigate")
def navigate_campus(req: NavigateRequest) -> dict[str, Any]:
    try:
        return agent.navigator.astar_path(req.start, req.goal)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/notices")
def public_notices() -> dict[str, Any]:
    return {"notices": db.list_notices()}


# --- Professor / Admin Endpoints ---
@app.post("/api/admin/login")
def admin_login(req: LoginRequest, request: Request) -> dict[str, str]:
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    recent_failures = [t for t in FAILED_LOGINS[client_ip] if now - t < LOGIN_WINDOW_SECONDS]
    FAILED_LOGINS[client_ip] = recent_failures

    if len(recent_failures) >= MAX_LOGIN_ATTEMPTS:
        raise HTTPException(
            status_code=429,
            detail="Too many failed login attempts. Please try again in 5 minutes.",
        )

    user = db.verify_admin(req.username.strip(), req.password)
    if not user:
        FAILED_LOGINS[client_ip].append(now)
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    FAILED_LOGINS.pop(client_ip, None)
    _prune_sessions()
    if len(ACTIVE_SESSIONS) >= MAX_ACTIVE_SESSIONS:
        oldest_token = next(iter(ACTIVE_SESSIONS))
        ACTIVE_SESSIONS.pop(oldest_token, None)

    token = secrets.token_urlsafe(32)
    ACTIVE_SESSIONS[token] = {
        "username": user["username"],
        "display_name": user["display_name"],
        "expires_at": now + SESSION_TTL_SECONDS,
    }
    return {"token": token, "display_name": user["display_name"], "username": user["username"]}


@app.post("/api/admin/logout")
def admin_logout(authorization: str | None = Header(default=None)) -> dict[str, bool]:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        ACTIVE_SESSIONS.pop(token, None)
    return {"ok": True}


@app.get("/api/admin/overview")
def admin_overview(user: dict[str, str] = Depends(require_admin)) -> dict[str, Any]:
    learning = db.get_learning_summary(threshold=AUTO_RETRAIN_THRESHOLD)
    learning["is_retraining"] = agent.is_retraining
    return {
        "user": user,
        "college_name": agent.college_name,
        "analytics": db.get_analytics(),
        "model_metrics": agent.classifier.last_metrics,
        "intents_count": len(agent.intents),
        "notices": db.list_notices(),
        "unanswered": db.list_unanswered("pending"),
        "learning": learning,
        "documents": db.list_documents(session_id=None, include_official=True),
    }


@app.post("/api/admin/docs/upload")
async def admin_upload_doc(
    file: UploadFile = File(...),
    _: dict[str, str] = Depends(require_admin),
) -> dict[str, Any]:
    raw_bytes = await file.read()
    try:
        doc = agent.rag.ingest_upload(
            filename=file.filename or "official_doc.txt",
            raw_bytes=raw_bytes,
            scope="official",
            session_id="official",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"ok": True, "document": doc}


@app.delete("/api/admin/docs/{doc_id}")
def admin_delete_doc(doc_id: int, _: dict[str, str] = Depends(require_admin)) -> dict[str, bool]:
    if not db.delete_document(doc_id, is_admin=True):
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"ok": True}


@app.get("/api/admin/learning")
def admin_learning_status(_: dict[str, str] = Depends(require_admin)) -> dict[str, Any]:
    summary = db.get_learning_summary(threshold=AUTO_RETRAIN_THRESHOLD)
    summary["is_retraining"] = agent.is_retraining
    summary["model_metrics"] = agent.classifier.last_metrics
    return summary


@app.get("/api/admin/export")
def admin_export_knowledge(_: dict[str, str] = Depends(require_admin)) -> dict[str, Any]:
    return {
        "college_name": agent.college_name,
        "exported_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "learning_summary": db.get_learning_summary(threshold=AUTO_RETRAIN_THRESHOLD),
        "intents": agent.intents,
    }


@app.get("/api/admin/intents")
def admin_get_intents(_: dict[str, str] = Depends(require_admin)) -> dict[str, Any]:
    return {"intents": agent.intents}


@app.post("/api/admin/intents")
def admin_upsert_intent(
    req: IntentUpsertRequest,
    _: dict[str, str] = Depends(require_admin),
) -> dict[str, Any]:
    clean_tag = req.tag.strip().lower().replace(" ", "_")
    clean_patterns = [p.strip() for p in req.patterns if p.strip()]
    clean_responses = [r.strip() for r in req.responses if r.strip()]
    if not clean_patterns or not clean_responses:
        raise HTTPException(status_code=400, detail="At least one pattern and one response are required.")

    updated_list = list(agent.intents)
    existing_idx = next((i for i, item in enumerate(updated_list) if item["tag"] == clean_tag), None)
    new_entry: dict[str, Any] = {
        "tag": clean_tag,
        "category": req.category.strip(),
        "patterns": clean_patterns,
        "responses": clean_responses,
    }
    if req.quick_action:
        new_entry["quick_action"] = req.quick_action

    if existing_idx is not None:
        updated_list[existing_idx] = new_entry
    else:
        updated_list.append(new_entry)

    agent.save_intents(updated_list)
    return {"ok": True, "intent": new_entry, "total_intents": len(updated_list)}


@app.delete("/api/admin/intents/{tag}")
def admin_delete_intent(tag: str, _: dict[str, str] = Depends(require_admin)) -> dict[str, Any]:
    updated_list = [item for item in agent.intents if item["tag"] != tag]
    if len(updated_list) == len(agent.intents):
        raise HTTPException(status_code=404, detail="Intent not found.")
    agent.save_intents(updated_list)
    return {"ok": True, "total_intents": len(updated_list)}


@app.post("/api/admin/retrain")
def admin_retrain(_: dict[str, str] = Depends(require_admin)) -> dict[str, Any]:
    metrics = agent.reload_knowledge_base(retrain=True)
    db.log_model_version(
        version_label=db.get_next_version_label(),
        num_intents=int(metrics.get("num_intents", len(agent.intents))),
        num_samples=int(metrics.get("num_samples", 0)),
        train_accuracy=float(metrics.get("train_accuracy", 0.0)),
        val_accuracy=float(metrics.get("val_accuracy", metrics.get("train_accuracy", 0.0))),
        previous_val_accuracy=float(metrics.get("val_accuracy", 0.0)),
        new_samples_added=0,
        status="promoted",
        notes="Manual faculty retrain from Admin Portal.",
    )
    return {"ok": True, "model_metrics": metrics, "learning_status": agent._learning_snapshot()}


@app.post("/api/admin/notices")
def admin_add_notice(
    req: NoticeCreateRequest,
    _: dict[str, str] = Depends(require_admin),
) -> dict[str, Any]:
    notice = db.add_notice(req.title, req.content, req.category)
    return {"ok": True, "notice": notice}


@app.delete("/api/admin/notices/{notice_id}")
def admin_delete_notice(
    notice_id: int,
    _: dict[str, str] = Depends(require_admin),
) -> dict[str, bool]:
    if not db.delete_notice(notice_id):
        raise HTTPException(status_code=404, detail="Notice not found.")
    return {"ok": True}


@app.post("/api/admin/unanswered/{query_id}/resolve")
def admin_resolve_unanswered(
    query_id: int,
    req: ResolveUnansweredRequest,
    _: dict[str, str] = Depends(require_admin),
) -> dict[str, Any]:
    pending = db.list_unanswered("pending")
    target_row = next((r for r in pending if r["id"] == query_id), None)
    if not target_row:
        raise HTTPException(status_code=404, detail="Pending query not found.")

    clean_tag = req.target_tag.strip().lower().replace(" ", "_")
    updated_list = list(agent.intents)
    existing_idx = next((i for i, item in enumerate(updated_list) if item["tag"] == clean_tag), None)

    if req.mode == "existing":
        if existing_idx is None:
            raise HTTPException(status_code=404, detail=f"Intent '{clean_tag}' not found.")
        if target_row["query"] not in updated_list[existing_idx]["patterns"]:
            updated_list[existing_idx]["patterns"].append(target_row["query"])
    else:
        if not req.response_text or not req.response_text.strip():
            raise HTTPException(status_code=400, detail="Response text is required for a new FAQ.")
        if existing_idx is not None:
            if target_row["query"] not in updated_list[existing_idx]["patterns"]:
                updated_list[existing_idx]["patterns"].append(target_row["query"])
            updated_list[existing_idx]["responses"] = [req.response_text.strip()]
        else:
            updated_list.append(
                {
                    "tag": clean_tag,
                    "category": req.category.strip(),
                    "patterns": [target_row["query"]],
                    "responses": [req.response_text.strip()],
                }
            )

    agent.save_intents(updated_list)
    db.resolve_unanswered(query_id, clean_tag)
    metrics = agent.reload_knowledge_base(retrain=req.retrain_now)
    return {"ok": True, "resolved_intent": clean_tag, "model_metrics": metrics}


@app.delete("/api/admin/unanswered/{query_id}")
def admin_dismiss_unanswered(
    query_id: int,
    _: dict[str, str] = Depends(require_admin),
) -> dict[str, bool]:
    if not db.dismiss_unanswered(query_id):
        raise HTTPException(status_code=404, detail="Query not found.")
    return {"ok": True}
