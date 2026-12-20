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
