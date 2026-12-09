"""
tests/test_slice5_agentic_tdd.py - Red-Green TDD for Maryam Miradi's Agentic Patterns:
1. Level 1-3 SKILL.md + Playbook loading (qnx-skill/SKILL.md).
2. Pattern 12 Evaluator-Optimizer Loop: Attempt 1 fails sandbox latency -> critiques -> Attempt 2 passes.
3. Level 5 Continual Learning: Persists learned mistake rules into lessons_learned.json.
4. Layer 13 Observability: SQLite audit trace persistence for agent runs and HITL approvals.
5. Non-car multi-industry blind evaluation suite.
6. Honest escalation when physical hardware overload cannot meet deadline.
"""
import os
import random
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
    assert "stronger core isolation" in saved_lessons or "cpu_runmask" in saved_lessons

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

def test_non_car_multi_industry_blind_eval_suite(tmp_path):
    """EVAL HARNESS: Stress-tests 25 blind non-car scenarios across Medical, Robotics, Aerospace, Energy & Telecom."""
    from host_dashboard.server.optimizer import run_evaluator_optimizer_loop

    rng = random.Random(2026)
    lessons_file = tmp_path / "non_car_lessons.json"

    non_car_domains = [
        ("medical_ventilator", 5000),
        ("surgical_robot_arm", 1500),
        ("avionics_flight_bus", 4000),
        ("smart_grid_breaker", 3000),
        ("telecom_5g_baseband", 2500),
    ]

    for i in range(25):
        domain, deadline = non_car_domains[i % len(non_car_domains)]
        cpu_pct = round(rng.uniform(60.0, 98.5), 1)
        prio = rng.randint(18, 29)
        telemetry = {
            "profile": domain,
            "safety_proc": f"anon_rt_{i}",
            "deadline_us": deadline,
            "max_latency_us": int(deadline * rng.uniform(1.8, 4.5)),
            "culprit": {"pid": 500 + i, "name": f"anon_bg_{i}", "cpu_pct": cpu_pct, "priority": prio, "runmask": "0x01"},
        }
        res = run_evaluator_optimizer_loop(telemetry=telemetry, lessons_path=lessons_file)
        assert res["sandbox_verified"] is True, f"Failed non-car domain {domain} on run {i}"
        assert res["verified_latency_us"] < deadline

def test_honest_escalation_when_scenario_unsolvable(tmp_path):
    """SAFETY BOUNDARY: Refuses to fake a pass when physical hardware overload cannot meet deadline."""
    from host_dashboard.server.optimizer import run_evaluator_optimizer_loop

    lessons_file = tmp_path / "escalation_lessons.json"
    impossible_telemetry = {
        "profile": "surgical_laser",
        "safety_proc": "laser_cutoff",
        "deadline_us": 500,
        "max_latency_us": 4200,
        "culprit": {"pid": 999, "name": "anon_overload", "cpu_pct": 99.9, "priority": 30, "runmask": "0x01"},
    }
    res = run_evaluator_optimizer_loop(telemetry=impossible_telemetry, lessons_path=lessons_file)
    assert res["sandbox_verified"] is False
    assert res["escalated"] is True
    assert "ESCALATED TO HUMAN ENGINEER" in res["fix"]["diagnosis"]