"""FastAPI backend for CampusAssist AI (Student Chat Portal + Professor Admin Portal)."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ai.agent import CampusAgent
from data import db

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="CampusAssist AI — College Query Chatbot",
    description="Syllabus-aligned AI Chatbot (BTS57201A) with Student Chat & Professor Admin Portal",
    version="1.0.0",
)

agent = CampusAgent(BASE_DIR)

# Simple in-memory session store for Professor Admin logins
ACTIVE_SESSIONS: dict[str, dict[str, str]] = {}


# --- Request Schemas ---
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)


class EligibilityRequest(BaseModel):
    attendance: float = Field(..., ge=0, le=100)
    medical_certificate: bool = False
    fee_cleared: bool = True


class NavigateRequest(BaseModel):
    start: str
    goal: str


class LoginRequest(BaseModel):
    username: str
    password: str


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
def require_admin(authorization: str | None = Header(default=None)) -> dict[str, str]:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Professor authentication required.")
    token = authorization.removeprefix("Bearer ").strip()
    user = ACTIVE_SESSIONS.get(token)
    if not user:
        raise HTTPException(status_code=401, detail="Session expired. Please log in again.")
    return user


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
        "locations": agent.navigator.list_locations(),
        "notices_count": len(notices),
        "notices": notices[:5],
    }


@app.post("/api/chat")
def chat(req: ChatRequest) -> dict[str, Any]:
    return agent.respond(req.message)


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
def admin_login(req: LoginRequest) -> dict[str, str]:
    user = db.verify_admin(req.username.strip(), req.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    token = secrets.token_urlsafe(24)
    ACTIVE_SESSIONS[token] = user
    return {"token": token, "display_name": user["display_name"], "username": user["username"]}


@app.post("/api/admin/logout")
def admin_logout(authorization: str | None = Header(default=None)) -> dict[str, bool]:
    if authorization and authorization.startswith("Bearer "):
        token = authorization.removeprefix("Bearer ").strip()
        ACTIVE_SESSIONS.pop(token, None)
    return {"ok": True}


@app.get("/api/admin/overview")
def admin_overview(user: dict[str, str] = Depends(require_admin)) -> dict[str, Any]:
    return {
        "user": user,
        "college_name": agent.college_name,
        "analytics": db.get_analytics(),
        "model_metrics": agent.classifier.last_metrics,
        "intents_count": len(agent.intents),
        "notices": db.list_notices(),
        "unanswered": db.list_unanswered("pending"),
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
    return {"ok": True, "model_metrics": metrics}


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
