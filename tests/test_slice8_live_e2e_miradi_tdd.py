import os, socket, subprocess, time, urllib.request
import pytest
from fastapi.testclient import TestClient
from host_dashboard.server.app import _load_dotenv, app
from host_dashboard.server.optimizer import PROFILES, run_evaluator_optimizer_loop

_load_dotenv()

@pytest.mark.parametrize("industry", list(PROFILES.keys()))
def test_live_gemini_multi_industry_e2e(industry, tmp_path, monkeypatch):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key or key.startswith("YOUR_"):
        pytest.skip("No live GEMINI_API_KEY configured")
    monkeypatch.setenv("DEMO_MODE", "0")
    # This test checks the Gemini loop, not the QNX VMs: use the offline sandbox twin even if a VM is running.
    monkeypatch.setattr("qnx_sandbox_executor.is_qemu_port_open", lambda *a, **k: False)
    cfg = PROFILES[industry]
    tel = {
        "profile": industry,
        "safety_proc": cfg["safety_proc"],
        "deadline_us": cfg["deadline_us"],
        "max_latency_us": int(cfg["deadline_us"] * 1.45),
        "culprit": {"pid": 301, "name": cfg["contender_proc"], "cpu_pct": 94.0, "priority": 24, "runmask": "0x01"},
    }
    res = run_evaluator_optimizer_loop(tel, lessons_path=tmp_path / "lessons.json")
    assert res["sandbox_verified"] is True
    assert res["verified_latency_us"] < cfg["deadline_us"]
    assert "gemini" in res["fix"]["source"].lower()
    assert 1 <= res["fix"]["new_priority"] <= 15

def test_e2e_browser_multi_industry_and_trace_ui(tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    with socket.socket() as s:
        s.bind(("", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "DEMO_MODE": "1", "PYTHONPATH": ".", "QNX_AUDIT_DB": str(tmp_path / "e2e.db")}
    proc = subprocess.Popen(["python", "-m", "uvicorn", "host_dashboard.server.app:app", "--port", str(port)], env=env)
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
            # Wait for JS init: workflow step-1 should be active
            page.wait_for_selector("#step-1.active", timeout=10000)
            for prof in ["medical", "robotics", "aerospace"]:
                page.select_option("#profile-select", prof)
                page.wait_for_selector("#step-1.active", timeout=10000)
                page.click("#btn-inject-chaos")
                page.wait_for_selector("text=OTA BLOCKED")
                page.click("#btn-ai-optimize")
                page.wait_for_selector("#hitl-approve-btn")
                page.click("#hitl-approve-btn")
                page.wait_for_selector("text=SAFE TO DEPLOY")
            assert len(page.locator("#audit-trace-list li").all()) >= 3
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)
