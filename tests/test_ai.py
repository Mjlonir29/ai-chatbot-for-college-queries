"""Automated tests covering Modules I–V and FastAPI Student + Professor endpoints."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from app import app  # noqa: E402


client = TestClient(app)


def test_module_ii_astar_navigation() -> None:
    res = client.post("/api/tools/navigate", json={"start": "main_gate", "goal": "ai_lab"})
    assert res.status_code == 200
    data = res.json()
    assert data["algorithm"] == "A* Search"
    assert data["path"][0]["id"] == "main_gate"
    assert data["path"][-1]["id"] == "ai_lab"
    assert data["total_distance_m"] > 0
    assert data["nodes_explored"] <= data["bfs_nodes_explored"]


def test_module_iii_rule_engine() -> None:
    # 68% + medical + fees paid -> Condonation eligible
    res = client.post(
        "/api/tools/eligibility",
        json={"attendance": 68, "medical_certificate": True, "fee_cleared": True},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "CONDONATION_ELIGIBLE"
    assert data["rule_id"] == "R3_MEDICAL_CONDONATION"

    # Unpaid fees -> Hold regardless of high attendance
    res_hold = client.post(
        "/api/tools/eligibility",
        json={"attendance": 90, "medical_certificate": False, "fee_cleared": False},
    )
    assert res_hold.json()["status"] == "ON_HOLD_FEE_DUE"


def test_chat_pipeline_all_modules() -> None:
    # Module IV + V: Syllabus query across semesters (including minor typo)
    res_syl = client.post("/api/chat", json={"message": "what is semester 5 ai sylabus"})
    assert res_syl.status_code == 200
    syl = res_syl.json()
    assert syl["intent"] == "sem5_6_third_year"
    assert syl["decision_tier"] == "confident"

    # All-semester coverage checks (1st Year, 2nd Year, Final Year, CGPA, Backlogs, Wi-Fi, Internship NOC)
    expected_routes = [
        ("what are the sem 1 and sem 2 subjects", "sem1_2_first_year"),
        ("what subjects are in sem 3 and sem 4", "sem3_4_second_year"),
        ("final year sem 7 and sem 8 project rules", "sem7_8_final_year"),
        ("how is cgpa and sgpa calculated", "grading_cgpa_sgpa"),
        ("what happens if i have a backlog", "backlog_supplementary"),
        ("how to connect to campus wifi", "wifi_it_support"),
        ("how to get noc for summer internship", "summer_internship_noc"),
    ]
    for q_text, expected_tag in expected_routes:
        resp = client.post("/api/chat", json={"message": q_text})
        assert resp.status_code == 200
        body = resp.json()
        assert body["intent"] == expected_tag, f"Query '{q_text}' predicted {body['intent']}"
        assert body["decision_tier"] == "confident"

    # Module II via natural language chat
    res_nav = client.post("/api/chat", json={"message": "how to reach ai lab from main gate"})
    assert res_nav.status_code == 200
    assert res_nav.json()["intent"] == "campus_directions"
    assert res_nav.json()["route"]["total_distance_m"] > 0

    # Module III via natural language chat
    res_elig = client.post("/api/chat", json={"message": "my attendance is 69% with medical certificate"})
    assert res_elig.status_code == 200
    assert res_elig.json()["eligibility"]["status"] == "CONDONATION_ELIGIBLE"

    # Module V unknown query logging
    res_unk = client.post("/api/chat", json={"message": "zxqvblarg quantum pizza recipe"})
    assert res_unk.status_code == 200
    assert res_unk.json()["decision_tier"] == "unknown"


def test_professor_auth_and_overview() -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "SAMEORIGIN"

    bad = client.post("/api/admin/login", json={"username": "professor", "password": "wrong"})
    assert bad.status_code == 401

    good = client.post("/api/admin/login", json={"username": "professor", "password": "brainware123"})
    assert good.status_code == 200
    token = good.json()["token"]

    ov = client.get("/api/admin/overview", headers={"Authorization": f"Bearer {token}"})
    assert ov.status_code == 200
    assert "analytics" in ov.json()


def test_login_rate_limiting() -> None:
    for _ in range(5):
        resp = client.post("/api/admin/login", json={"username": "professor", "password": "bad_password"})
        assert resp.status_code in (401, 429)
    locked = client.post("/api/admin/login", json={"username": "professor", "password": "bad_password"})
    assert locked.status_code == 429


def test_multiturn_conversation_and_rag_upload() -> None:
    sid = "pytest_session_conv"
    client.post("/api/chat/reset", json={"session_id": sid})

    # Turn 1: Navigation sets last_location = central_library
    r1 = client.post("/api/chat", json={"message": "how to reach library from main gate", "session_id": sid})
    assert r1.status_code == 200
    assert r1.json()["route"]["goal"] == "central_library"

    # Turn 2: Contextual follow-up uses last_location as start
    r2 = client.post("/api/chat", json={"message": "and from there to canteen?", "session_id": sid})
    assert r2.status_code == 200
    r2_data = r2.json()
    assert r2_data["intent"] == "campus_directions"
    assert r2_data["route"]["start"] == "central_library"
    assert r2_data["route"]["goal"] == "cafeteria"

    # Turn 3: Multi-turn rule follow-up
    r3 = client.post("/api/chat", json={"message": "my attendance is 68%", "session_id": sid})
    assert r3.status_code == 200
    assert r3.json()["eligibility"]["status"] == "CONDITIONAL_REVIEW"

    r4 = client.post("/api/chat", json={"message": "yes I have medical certificate", "session_id": sid})
    assert r4.status_code == 200
    assert r4.json()["eligibility"]["status"] == "CONDONATION_ELIGIBLE"

    # Local RAG: Upload a session document and query it
    sample_doc = (
        b"Brainware Robotics Club meets every Thursday at 4:00 PM in Innovation Lab Room 204.\n"
        b"Faculty Coordinator is Prof. Ananya Sen. Entry requires student ID card."
    )
    up = client.post(
        "/api/docs/upload",
        data={"session_id": sid},
        files={"file": ("robotics_notice.txt", sample_doc, "text/plain")},
    )
    assert up.status_code == 200
    doc_id = up.json()["document"]["id"]
    try:
        rag_resp = client.post(
            "/api/chat",
            json={"message": "When does the Brainware Robotics Club meet according to the uploaded file?", "session_id": sid},
        )
        assert rag_resp.status_code == 200
        rag_data = rag_resp.json()
        assert rag_data["intent"] == "local_document_rag"
        assert "Thursday" in rag_data["reply"]
        assert len(rag_data["citations"]) >= 1
    finally:
        client.delete(f"/api/docs/{doc_id}?session_id={sid}")
        client.post("/api/chat/reset", json={"session_id": sid})


def test_streaming_and_feedback_learning_status() -> None:
    res = client.post("/api/chat/stream", json={"message": "how is cgpa calculated", "session_id": "pytest_stream"})
    assert res.status_code == 200
    body = res.text
    assert "event: status" in body
    assert "event: delta" in body
    assert "event: done" in body

    st = client.get("/api/learning/status")
    assert st.status_code == 200
    st_data = st.json()
    assert st_data["threshold"] == 5
    assert "active_version" in st_data


def test_accuracy_guarded_classifier_training(tmp_path: Path) -> None:
    from ai.intent_nn import IntentClassifier

    sample_intents = [
        {
            "tag": "fees",
            "patterns": ["tuition fee", "semester fees", "fee payment", "how much fees", "pay college fees"],
            "responses": ["Pay online via ERP."],
        },
        {
            "tag": "library",
            "patterns": ["library timings", "borrow books", "central library", "library hours", "issue book"],
            "responses": ["Open 8 AM to 8 PM."],
        },
    ]
    clf = IntentClassifier(tmp_path / "artifacts")
    base_metrics = clf.train(sample_intents, epochs=45)
    assert base_metrics["num_intents"] == 2
    assert base_metrics["train_accuracy"] >= 80.0

    sample_intents[0]["patterns"].append("where do i submit semester fee")
    guarded = clf.train_with_guard(sample_intents, epochs=45)
    assert guarded["promoted"] is True
    assert guarded["val_accuracy"] >= 65.0


def test_health_wellness_and_ood_guard() -> None:
    # Real user sentence from bug report must route to health/medical leave, NOT greeting
    res_health = client.post("/api/chat", json={"message": "my health is not good"})
    assert res_health.status_code == 200
    h = res_health.json()
    assert h["intent"] == "leave_medical_application"
    assert h["decision_tier"] == "confident"
    assert "Medical" in h["reply"] or "medical" in h["reply"]

    # Exam stress query
    res_stress = client.post("/api/chat", json={"message": "i am stressed about exams"})
    assert res_stress.status_code == 200
    assert res_stress.json()["intent"] == "study_exam_stress_support"

    # OOD sentence containing the word "good" and "not" must NOT hijack to greeting
    res_ood = client.post("/api/chat", json={"message": "my quantum banana engine is not good today"})
    assert res_ood.status_code == 200
    assert res_ood.json()["intent"] != "greeting"
    assert res_ood.json()["decision_tier"] in ("unknown", "ambiguous")
