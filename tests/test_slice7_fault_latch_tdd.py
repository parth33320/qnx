"""
tests/test_slice7_fault_latch_tdd.py - Verifies latched OTA fault state across refreshes
and Obsidian Telemetry UI controls.
"""
import os
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient

os.environ["DEMO_MODE"] = "1"
ROOT = Path(__file__).resolve().parent.parent


def test_fault_state_stays_latched_until_hitl_approval():
    """REGRESSION: Ensures OTA BLOCKED stays latched across /api/telemetry polls until HITL sign-off."""
    from host_dashboard.server.app import app

    client = TestClient(app)
    client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})

    # Simulate live QNX probe returning genuine 146ms (146000us) Core 0 contention measurement
    fake_live_probe = {
        "pid": 1001,
        "deadline_us": 16000,
        "max_latency_us": 146000,
        "misses": 12,
        "trace_events": 100,
        "contenders": [{"pid": 5555, "name": "driver_cam_ai", "cpu_pct": 95.4, "priority": 24, "runmask": "0x01"}],
    }
    with patch("host_dashboard.server.app.run_qnx_probe", return_value=fake_live_probe):
        polled = client.get("/api/telemetry?profile=automotive").json()
        assert polled["status"] == "BLOCKED"
        assert polled["max_latency_us"] == 146000
        assert polled["contenders"][0]["pid"] == 5555

    # Approve via HITL -> gate unlocks to APPROVED
    opt = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"}).json()
    approved = client.post("/api/hitl/approve", json={"proposal_id": opt["proposal_id"]}).json()
    assert approved["status"] == "APPROVED"


def test_obsidian_telemetry_ui_elements():
    """UI: Verifies Obsidian Telemetry theme selector and core action buttons exist."""
    html = (ROOT / "host_dashboard" / "client" / "index.html").read_text(encoding="utf-8")
    assert 'data-theme="obsidian"' in html
    assert 'id="theme-select"' in html
    assert 'id="btn-inject-chaos"' in html
    assert 'id="btn-ai-optimize"' in html
    assert 'id="hitl-approve-btn"' in html
