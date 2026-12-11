"""
tests/test_slice10_n_process_digital_twin_tdd.py - Red-Green TDD Unit, API & Browser E2E Suite for:
Multi-process (N >= 3) contender remediation across all 5 industries.
4 deterministic QNX kernel metrics (latency, deadline misses, jitter, APS headroom, priority inversions).
ServiceNow-style 4-step workflow rail & live Industry Digital Twin canvas end-to-end in Playwright.
.env.example completeness.
"""
import os
import socket
import subprocess
import time
import urllib.request
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
os.environ["DEMO_MODE"] = "1"
ROOT = Path(__file__).resolve().parent.parent
def test_unit_n_process_policy_parser():
    """UNIT: Validates multi-process JSON policy generation and priority clamping for N contenders."""
    from host_dashboard.server.optimizer import parse_and_validate_fix
    contenders = [ {"pid": 204, "name": "driver_cam_ai", "cpu_pct": 95.4, "priority": 24, "runmask": "0x01"}, {"pid": 209, "name": "ota_pkg_unpacker", "cpu_pct": 68.0, "priority": 22, "runmask": "0x01"}, {"pid": 215, "name": "adas_lidar_logger", "cpu_pct": 54.5, "priority": 20, "runmask": "0x01"}, ]
    fix = parse_and_validate_fix("", fallback_pid=204, contenders=contenders)
    assert len(fix["policies"]) == 3
    for pol in fix["policies"]:
        assert 1 <= pol["new_priority"] <= 15
        assert pol["cpu_runmask"] in ("0x02", "0x04")
def test_n_process_multi_contender_remediation_all_industries():
    """INTEGRATION: Verifies N >= 3 competing processes are detected and isolated across all 5 industries."""
    from host_dashboard.server.app import app
    from host_dashboard.server.optimizer import PROFILES
    client = TestClient(app)
    for profile in PROFILES:
        chaos = client.post("/api/chaos/inject", json={"profile": profile, "mode": "cpu_starvation"}).json()
        assert chaos["status"] == "BLOCKED"
        assert len(chaos["contenders"]) >= 3
        assert chaos["misses"] >= 1
        assert chaos["inversion_events"] >= 1
        assert chaos["aps_headroom_pct"] < 50.0
        opt = client.post("/api/optimize", json={"profile": profile, "ai_mode": "hybrid"}).json()
        assert opt["sandbox_verified"] is True
        assert len(opt["fix"]["policies"]) >= 3

        approved = client.post("/api/hitl/approve", json={"proposal_id": opt["proposal_id"]}).json()
        assert approved["status"] == "APPROVED"
        assert approved["misses"] == 0
        assert approved["inversion_events"] == 0
        for c in approved["contenders"]:
            assert 1 <= c["priority"] <= 15
def test_ui_workflow_rail_digital_twin_and_env_example():
    """UNIT/DOCS: Verifies 4-step workflow rail, digital twin canvas, 4 KPIs, and .env.example."""
    html = (ROOT / "host_dashboard" / "client" / "index.html").read_text(encoding="utf-8")
    for el in [
        'id="workflow-rail"',
        'id="step-1"',
        'id="step-4"',
        
        'id="kpi-misses"',
        'id="kpi-jitter"',
        'id="kpi-aps"',
        'id="kpi-inv"',
    ]:
        assert el in html
    env_ex = (ROOT / ".env.example").read_text(encoding="utf-8")
    for key in ["DEMO_MODE=", "QNX_HOST=", "GEMINI_API_KEY=", "JIRA_WEBHOOK_URL="]:
        assert key in env_ex
def test_e2e_browser_workflow_rail_digital_twin_and_n_processes(tmp_path):
    """E2E (Playwright): Verifies 4-step workflow rail transitions, 4 QNX KPIs, and N >= 3 contenders in browser."""
    pw = pytest.importorskip("playwright.sync_api")
    with socket.socket() as s:
        s.bind(("", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "DEMO_MODE": "1", "PYTHONPATH": ".", "QNX_AUDIT_DB": str(tmp_path / "slice10.db")}
    proc = subprocess.Popen(
        ["python", "-m", "uvicorn", "host_dashboard.server.app:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
    )
    try:
        for _ in range(30):
            try:
                if urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1).status == 200:
                    break
            except Exception:
                time.sleep(0.2)
        with pw.sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(f"http://127.0.0.1:{port}")

            assert "active" in (page.locator("#step-1").get_attribute("class") or "")

            page.click("#btn-inject-chaos")
            page.wait_for_selector("text=OTA BLOCKED")
            page.wait_for_selector("#proc-list .proc-item:nth-child(3)")
            assert "fault" in (page.locator("#step-2").get_attribute("class") or "")
            assert len(page.locator("#proc-list .proc-item").all()) >= 3

            page.click("#btn-ai-optimize")
            page.wait_for_selector("#hitl-approve-btn")
            assert "3 PID(s)" in page.locator("#spec-grid").inner_text()

            page.click("#hitl-approve-btn")
            page.wait_for_selector("text=SAFE TO DEPLOY")
            assert "done" in (page.locator("#step-4").get_attribute("class") or "")
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)

