"""
tests/test_slice5_agentic_tdd.py - Red-Green TDD for Maryam Miradi's Agentic Patterns:
1. Level 1-3 SKILL.md + Playbook loading (qnx-skill/SKILL.md).
2. Pattern 12 Evaluator-Optimizer Loop: Attempt 1 fails sandbox latency -> critiques -> Attempt 2 passes.
3. Level 5 Continual Learning: Persists learned mistake rules into lessons_learned.json.
4. Layer 13 Observability: SQLite audit trace persistence for agent runs and HITL approvals.
"""
import os
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

os.environ["DEMO_MODE"] = "1"

def test_unit_skill_md_playbook_loads():
    """LEVEL 1-2: Verifies qnx-skill/SKILL.md exists and loads QNX 8.0 engineering rules."""
    from host_dashboard.server.optimizer import load_qnx_skill_playbook

    skill_text = load_qnx_skill_playbook()
    assert "name: qnx-realtime-tuner" in skill_text
    assert "Core Isolation" in skill_text
    assert "Priority Clamping" in skill_text

def test_agentic_evaluator_optimizer_self_correction_loop(tmp_path):
    """PATTERN 12 & LEVEL 5: Attempt 1 fails deadline -> Evaluator rejects -> Attempt 2 self-corrects & logs lesson."""
    from host_dashboard.server.optimizer import run_evaluator_optimizer_loop

    lessons_file = tmp_path / "lessons_learned.json"
    telemetry = {
        "profile": "automotive",
        "safety_proc": "safety_cluster",
        "deadline_us": 16000,
        "max_latency_us": 49600,
        "culprit": {"pid": 204, "name": "anon_proc_204", "cpu_pct": 96.5, "priority": 26, "runmask": "0x01"},
    }

    result = run_evaluator_optimizer_loop(
        telemetry=telemetry,
        ai_mode="hybrid",
        lessons_path=lessons_file,
    )

    # Must take at least 2 iterations (Attempt 1 fails gentle fix, Attempt 2 applies core isolation & passes)
    assert len(result["attempts"]) >= 2
    assert result["attempts"][0]["passed"] is False
    assert result["attempts"][-1]["passed"] is True
    assert result["verified_latency_us"] < 16000

    # Level 5 Continual Learning: Mistake from Attempt 1 saved as a reusable rule
    assert lessons_file.exists()
    saved_lessons = lessons_file.read_text(encoding="utf-8")
    assert "Core 0 saturation" in saved_lessons or "cpu_runmask" in saved_lessons

def test_api_optimize_exposes_agentic_attempt_trace():
    """INTEGRATION: /api/optimize returns multi-step Evaluator-Optimizer trace for the UI."""
    from host_dashboard.server.app import app

    client = TestClient(app)
    client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})
    res = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"})
    assert res.status_code == 200
    body = res.json()
    assert body["sandbox_verified"] is True
    assert len(body["attempts"]) >= 2
    assert body["attempts"][0]["passed"] is False
    assert body["attempts"][-1]["passed"] is True

def test_sqlite_persistent_audit_trace(tmp_path):
    """LAYER 13 OBSERVABILITY: Persists full agent attempt trace & HITL approval to SQLite."""
    from host_dashboard.server.app import app

    db_file = tmp_path / "test_audit.db"
    os.environ["QNX_AUDIT_DB"] = str(db_file)
    client = TestClient(app)

    client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})
    opt = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"}).json()
    client.post("/api/hitl/approve", json={"proposal_id": opt["proposal_id"]})

    logs = client.get("/api/audit-log").json()["traces"]
    assert len(logs) >= 1
    assert logs[0]["proposal_id"] == opt["proposal_id"]
    assert logs[0]["approved"] is True
    assert len(logs[0]["attempts"]) >= 2