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
    # Module IV + V: Syllabus query (including minor typo)
    res_syl = client.post("/api/chat", json={"message": "what is semester 5 ai sylabus"})
    assert res_syl.status_code == 200
    syl = res_syl.json()
    assert syl["intent"] == "sem5_syllabus"
    assert syl["decision_tier"] == "confident"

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
    bad = client.post("/api/admin/login", json={"username": "professor", "password": "wrong"})
    assert bad.status_code == 401

    good = client.post("/api/admin/login", json={"username": "professor", "password": "brainware123"})
    assert good.status_code == 200
    token = good.json()["token"]

    ov = client.get("/api/admin/overview", headers={"Authorization": f"Bearer {token}"})
    assert ov.status_code == 200
    assert "analytics" in ov.json()
