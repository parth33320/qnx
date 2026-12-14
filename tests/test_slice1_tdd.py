"""
tests/test_slice1_tdd.py - Red-Green TDD Unit & End-to-End Suite for QNX-Gate Slice 1.
Run `pytest -v` before creating implementation files to verify RED phase,
then run `pytest -v` after adding code to verify GREEN phase.
"""
import os
import socket
import subprocess
import time
import urllib.request
import pytest
from fastapi.testclient import TestClient

os.environ["DEMO_MODE"] = "1"


def test_unit_trace_anomaly_detection():
    """UNIT: Detects deadline violation when max_latency_us exceeds profile threshold."""
    from host_dashboard.server.optimizer import analyze_telemetry

    healthy = analyze_telemetry(
        profile="automotive",
        safety_proc="safety_cluster",
        deadline_us=16000,
        max_latency_us=1420,
        contenders=[{"pid": 204, "name": "driver_cam_ai", "cpu_pct": 32.0, "priority": 10}],
    )
    assert healthy["status"] == "APPROVED"
    assert healthy["violation"] is False

    regressed = analyze_telemetry(
        profile="automotive",
        safety_proc="safety_cluster",
        deadline_us=16000,
        max_latency_us=48500,
        contenders=[{"pid": 204, "name": "driver_cam_ai", "cpu_pct": 94.5, "priority": 24}],
    )
    assert regressed["status"] == "BLOCKED"
    assert regressed["violation"] is True
    assert regressed["culprit"]["name"] == "driver_cam_ai"


def test_unit_guardrail_sanitizes_ai_json_output():
    """UNIT: Strips markdown fences and enforces safe QNX priority/core bounds."""
    from host_dashboard.server.optimizer import parse_and_validate_fix

    raw_llm_reply = """```json
    {
      "target_pid": 204,
      "new_priority": 999,
      "cpu_runmask": "0x02",
      "aps_budget_pct": 25,
      "diagnosis": "driver_cam_ai preempted safety_cluster on CPU 0."
    }
    ```"""
    clean = parse_and_validate_fix(raw_llm_reply, fallback_pid=204)
    assert clean["target_pid"] == 204
    # Guardrail clamps priority to safe non-critical range (1..15) so it never outranks safety (20+)
    assert 1 <= clean["new_priority"] <= 15
    assert clean["cpu_runmask"] == "0x02"
    assert 5 <= clean["aps_budget_pct"] <= 50


def test_api_closed_loop_lifecycle():
    """INTEGRATION: Baseline -> Inject OTA Chaos -> AI Tune & Sandbox Verify -> HITL Approve."""
    from host_dashboard.server.app import app

    client = TestClient(app)

    # 1. Baseline healthy check
    r0 = client.get("/api/telemetry?profile=automotive")
    assert r0.status_code == 200
    assert r0.json()["status"] == "APPROVED"

    # 2. Inject OTA regression (Noisy Neighbor)
    r1 = client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})
    assert r1.status_code == 200
    assert r1.json()["status"] == "BLOCKED"
    assert r1.json()["max_latency_us"] > r1.json()["deadline_us"]

    # 3. Closed-loop AI optimization + sandbox verification
    r2 = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"})
    assert r2.status_code == 200
    opt = r2.json()
    assert opt["sandbox_verified"] is True
    assert opt["after_latency_us"] < opt["deadline_us"]
    assert opt["awaiting_hitl"] is True

    # 4. Human-in-the-Loop (HITL) approval unlocks release gate
    r3 = client.post("/api/hitl/approve", json={"proposal_id": opt["proposal_id"]})
    assert r3.status_code == 200
    assert r3.json()["status"] == "APPROVED"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("", 0))
        return s.getsockname()[1]


def test_e2e_browser_tracer_bullet():
    """E2E (Playwright): Full visual flow in headless browser from chaos injection to HITL approval."""
    playwright = pytest.importorskip("playwright.sync_api")
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env["DEMO_MODE"] = "1"
    env["PYTHONPATH"] = "."

    proc = subprocess.Popen(
        ["python", "-m", "uvicorn", "host_dashboard.server.app:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"{base_url}/health", timeout=1) as resp:
                    if resp.status == 200:
                        break
            except Exception:
                time.sleep(0.25)

        with playwright.sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.goto(base_url)

            # Wait for JS init: workflow step-1 should be active
            page.wait_for_selector("#step-1.active", timeout=10000)

            # Click the button directly (matches slice10 pattern - button should be visible after JS init)
            page.click("#btn-inject-chaos")
            page.wait_for_selector("text=OTA BLOCKED", timeout=10000)

            # Run AI Closed-Loop Optimizer
            page.click("#btn-ai-optimize")
            page.wait_for_selector("text=Proposed QNX Kernel Policy", timeout=10000)

            # Click Human-in-the-Loop Approve
            page.click("#hitl-approve-btn")
            page.wait_for_selector("text=SAFE TO DEPLOY", timeout=10000)
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_api_blind_random_stress_test():
    """UNIT/API: Generates randomized anonymized workload contention and verifies AI recovery."""
    from host_dashboard.server.app import app

    client = TestClient(app)
    res = client.post("/api/chaos/blind-random", json={"profile": "automotive"})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "BLOCKED"
    assert data["blind_test_id"].startswith("BLIND-")
    # Process name is anonymized so AI cannot cheat using industry keywords
    assert data["contenders"][0]["name"].startswith("anon_proc_")
    assert data["max_latency_us"] > data["deadline_us"]