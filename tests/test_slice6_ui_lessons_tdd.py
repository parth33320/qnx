"""
tests/test_slice6_ui_lessons_tdd.py - Red-Green TDD for Cinematic Mission-Control UI + Launchers.
"""
import os
from pathlib import Path
from fastapi.testclient import TestClient

os.environ["DEMO_MODE"] = "1"
ROOT = Path(__file__).resolve().parent.parent


def test_api_lessons_and_audit_panel():
    from host_dashboard.server.app import app

    client = TestClient(app)
    client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})
    client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"})

    res = client.get("/api/lessons")
    assert res.status_code == 200
    assert len(res.json()["lessons"]) >= 1


def test_dashboard_and_launcher_artifacts():
    html = (ROOT / "host_dashboard" / "client" / "index.html").read_text(encoding="utf-8")
    # Cinematic Mission-Control UI elements
    assert 'id="proposal-card"' in html
    assert 'Proposed QNX Kernel Scheduling Policy' in html
    assert 'id="spec-grid"' in html
    assert 'id="attempts-list"' in html
    assert 'id="hitl-approve-btn"' in html
    assert 'id="tune-btn"' in html
    assert "/api/lessons" in html
    assert "/api/audit-log" in html

    ps1 = (ROOT / "start-local.ps1").read_text(encoding="utf-8")
    assert "pytest" in ps1
    assert "uvicorn" in ps1
    assert "http://127.0.0.1:8000" in ps1
