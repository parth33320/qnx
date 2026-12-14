"""Slice 11: live QNX numbers reach the dashboard unchanged (no invented values in live mode)."""
import pytest

from host_dashboard.server import app as app_module
from host_dashboard.server.qnx_bridge import parse_qnx_probe_output
from qnx_sandbox_executor import (
    build_qnx_remediation_command,
    parse_safety_cluster_output,
    runmask_to_core,
)

FAULT_STDOUT = (
    '{"pid":4108,"deadline_us":16000,"max_latency_us":93419,"misses":30,'
    '"min_latency_us":40732,"avg_latency_us":61000,"elapsed_us":2100000}\n'
    "CONTENDER_PID=4103 CONTENDER_CPU=100.0 CONTENDER_PRIO=24 CONTENDER_RUNMASK=0x00000001\n"
)
HEALTHY_STDOUT = (
    '{"pid":4110,"deadline_us":16000,"max_latency_us":2610,"misses":0,'
    '"min_latency_us":835,"avg_latency_us":1641,"elapsed_us":349374}\n'
)


@pytest.mark.parametrize("mask,core", [("0x01", 0), ("0x02", 1), ("0x04", 2), ("0x06", 1), ("0x00000002", 1), ("zz", 1), ("", 1)])
def test_runmask_to_core_picks_lowest_core(mask, core):
    assert runmask_to_core(mask) == core


def test_remediation_command_pins_both_processes():
    cmd = build_qnx_remediation_command(
        {"contender_core": 1, "safety_core": 0, "contender_priority": 10, "contender_seconds": 10}, deadline_us=16000
    )
    assert "on -C 1 -p 10 /tmp/chaos_workload 10 10" in cmd
    assert "on -C 0 /tmp/safety_cluster 16000 30" in cmd
    assert cmd.startswith("slay -f -Q chaos_workload")


def test_probe_parser_reads_real_cpu_prio_mask_and_min():
    res = parse_qnx_probe_output(FAULT_STDOUT, contender_name="driver_cam_ai")
    assert res["max_latency_us"] == 93419
    assert res["min_latency_us"] == 40732
    assert res["misses"] == 30
    c = res["contenders"][0]
    assert (c["pid"], c["cpu_pct"], c["priority"], c["runmask"]) == (4103, 100.0, 24, "0x01")


def test_probe_parser_without_contender_line_has_pid_zero():
    res = parse_qnx_probe_output(HEALTHY_STDOUT)
    assert res["contenders"][0]["pid"] == 0
    assert res["min_latency_us"] == 835


def test_sandbox_parser_uses_real_spread_for_jitter():
    res = parse_safety_cluster_output(HEALTHY_STDOUT, deadline_us=16000)
    assert res["p99_latency_us"] == 2610
    assert res["jitter_us"] == 2610 - 835
    assert res["passed"] is True


def _fresh_state(monkeypatch, stdout):
    monkeypatch.setattr(app_module, "_STATE", {})
    monkeypatch.setattr(
        app_module, "run_qnx_probe", lambda deadline_us, contender_name: parse_qnx_probe_output(stdout, contender_name)
    )


def test_live_telemetry_uses_only_real_numbers(monkeypatch):
    _fresh_state(monkeypatch, FAULT_STDOUT)
    rep = app_module.get_telemetry("automotive")
    assert rep["qnx_live"] is True
    assert rep["max_latency_us"] == 93419
    assert rep["misses"] == 30
    assert rep["jitter_us"] == 93419 - 40732
    assert rep["aps_headroom_pct"] is None
    assert rep["inversion_events"] is None
    assert len(rep["contenders"]) == 1
    c = rep["contenders"][0]
    assert (c["pid"], c["cpu_pct"], c["priority"], c["runmask"]) == (4103, 100.0, 24, "0x01")


def test_live_telemetry_drops_invented_secondary_contenders(monkeypatch):
    _fresh_state(monkeypatch, FAULT_STDOUT)
    st = app_module._get_profile_state("automotive")
    st["contenders"].append({"pid": 215, "name": "fake", "cpu_pct": 54.5, "priority": 20, "runmask": "0x01"})
    rep = app_module.get_telemetry("automotive")
    assert [c["pid"] for c in rep["contenders"]] == [4103]


def test_live_telemetry_with_no_contender_shows_not_running(monkeypatch):
    _fresh_state(monkeypatch, HEALTHY_STDOUT)
    rep = app_module.get_telemetry("automotive")
    assert rep["violation"] is False
    assert rep["contenders"][0]["pid"] == 0
    assert rep["contenders"][0]["cpu_pct"] == 0.0


def test_demo_mode_still_fills_every_kpi(monkeypatch):
    monkeypatch.setattr(app_module, "_STATE", {})
    monkeypatch.setattr(app_module, "run_qnx_probe", lambda **k: None)
    rep = app_module.get_telemetry("medical")
    assert rep["qnx_live"] is False
    assert rep["aps_headroom_pct"] is not None
    assert rep["inversion_events"] is not None


def test_ui_marks_demo_only_scenarios_and_blank_kpis():
    html = (app_module.Path(app_module.__file__).resolve().parent.parent / "client" / "index.html").read_text(encoding="utf-8")
    assert "demo mode only" in html
    assert "markDemoOnlyOptions" in html
    assert "Not measured on live QNX yet" in html


def test_live_badge_uses_qnx_own_version_answer(monkeypatch):
    out = FAULT_STDOUT + "QNX_UNAME=QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64\n"
    res = parse_qnx_probe_output(out)
    assert res["qnx_version"] == "8.0.0"
    _fresh_state(monkeypatch, out)
    rep = app_module.get_telemetry("automotive")
    assert rep["qnx_version"] == "8.0.0"
    assert rep["qnx_uname"].startswith("QNX ")


def test_per_check_times_from_qnx_reach_the_dashboard(monkeypatch):
    """The 30 real check times printed by safety_cluster are passed to the UI unchanged."""
    times = [1827, 1010, 513, 2392] + [1500] * 26
    out = ('{"pid":1,"deadline_us":16000,"max_latency_us":2392,"misses":0,"min_latency_us":513,'
           '"avg_latency_us":1500,"elapsed_us":348889,"samples_us":[' + ",".join(map(str, times)) + ']}')
    res = parse_qnx_probe_output(out)
    assert res["samples_us"] == times
    _fresh_state(monkeypatch, out)
    rep = app_module.get_telemetry("automotive")
    assert rep["samples_us"] == times


def test_old_safety_cluster_without_times_still_works():
    res = parse_qnx_probe_output('{"pid":1,"deadline_us":16000,"max_latency_us":900,"misses":0}')
    assert "samples_us" not in res
    assert res["max_latency_us"] == 900


def test_audit_log_records_when_a_fix_was_approved(tmp_path, monkeypatch):
    """History shows when a person approved the fix; old databases are upgraded in place."""
    import sqlite3
    from host_dashboard.server import audit_store

    db = tmp_path / "old.db"
    conn = sqlite3.connect(db)  # an old database without the approved_at column
    conn.execute(
        "CREATE TABLE audit_traces (proposal_id TEXT PRIMARY KEY, profile TEXT NOT NULL, before_us INTEGER NOT NULL,"
        " after_us INTEGER NOT NULL, deadline_us INTEGER NOT NULL, attempts_json TEXT NOT NULL, fix_json TEXT NOT NULL,"
        " approved INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)"
    )
    conn.commit()
    conn.close()
    monkeypatch.setenv("QNX_AUDIT_DB", str(db))

    audit_store.save_proposal_trace("QNX-TEST01", "automotive", 50000, 7000, 16000, [], {"cpu_runmask": "0x02"})
    row = audit_store.list_audit_traces()[0]
    assert row["approved"] is False and row["approved_at"] is None
    audit_store.mark_proposal_approved("QNX-TEST01")
    row = audit_store.list_audit_traces()[0]
    assert row["approved"] is True and row["approved_at"]


def test_history_records_demo_or_real_qnx(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from host_dashboard.server import audit_store

    monkeypatch.setenv("QNX_AUDIT_DB", str(tmp_path / "a.db"))
    monkeypatch.setattr(app_module, "_STATE", {})  # own state: do not leave the shared demo blocked
    monkeypatch.setattr(app_module, "_PROPOSALS", {})
    client = TestClient(app_module.app)
    client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})
    client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"})
    row = audit_store.list_audit_traces()[0]
    assert row["fix"]["measured_on"] in ("demo (simulated)",) or row["fix"]["measured_on"].startswith("real QNX")


def test_start_over_stops_the_fault_and_forgets_waiting_fixes(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    monkeypatch.setenv("QNX_AUDIT_DB", str(tmp_path / "a.db"))
    monkeypatch.setattr(app_module, "_STATE", {})
    monkeypatch.setattr(app_module, "_PROPOSALS", {})
    stopped = []
    monkeypatch.setattr(app_module, "stop_qnx_chaos", lambda: stopped.append(1) or True)
    client = TestClient(app_module.app)
    assert client.post("/api/chaos/inject", json={"profile": "automotive"}).json()["violation"]
    client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"})
    r = client.post("/api/reset", json={"profile": "automotive"}).json()
    assert stopped and not r["violation"]
    assert not app_module._PROPOSALS


def test_pending_fix_survives_a_page_refresh(tmp_path, monkeypatch):
    """A tested fix waiting for approval can be loaded again (page refresh), and is gone after approval."""
    from fastapi.testclient import TestClient

    monkeypatch.setenv("QNX_AUDIT_DB", str(tmp_path / "a.db"))
    monkeypatch.setattr(app_module, "_STATE", {})
    monkeypatch.setattr(app_module, "_PROPOSALS", {})
    client = TestClient(app_module.app)
    client.post("/api/chaos/inject", json={"profile": "automotive"})
    opt = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"}).json()
    pend = client.get("/api/pending", params={"profile": "automotive"}).json()["pending"]
    assert [p["proposal_id"] for p in pend] == [opt["proposal_id"]]
    assert pend[0]["fix"] and pend[0]["sandbox_verified"]
    assert client.get("/api/pending", params={"profile": "medical"}).json()["pending"] == []
    client.post("/api/hitl/approve", json={"proposal_id": opt["proposal_id"]})
    assert client.get("/api/pending", params={"profile": "automotive"}).json()["pending"] == []


def test_reject_and_replaced_fixes_are_recorded(tmp_path, monkeypatch):
    """A person can reject a waiting fix; approving one fix closes the other waiting fixes as replaced."""
    from fastapi.testclient import TestClient
    from host_dashboard.server import audit_store

    monkeypatch.setenv("QNX_AUDIT_DB", str(tmp_path / "a.db"))
    monkeypatch.setattr(app_module, "_STATE", {})
    monkeypatch.setattr(app_module, "_PROPOSALS", {})
    client = TestClient(app_module.app)
    client.post("/api/chaos/inject", json={"profile": "automotive"})
    a = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"}).json()["proposal_id"]
    b = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"}).json()["proposal_id"]
    c = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"}).json()["proposal_id"]

    assert client.post("/api/hitl/reject", json={"proposal_id": a}).json()["status"] == "REJECTED"
    assert client.post("/api/hitl/reject", json={"proposal_id": a}).json()["status"] == "ERROR"  # already closed
    client.post("/api/hitl/approve", json={"proposal_id": c})
    assert client.get("/api/pending", params={"profile": "automotive"}).json()["pending"] == []
    rows = {r["proposal_id"]: r for r in audit_store.list_audit_traces()}
    assert rows[a]["closed_reason"] == "rejected" and not rows[a]["approved"]
    assert rows[b]["closed_reason"] == "replaced" and not rows[b]["approved"]
    assert rows[c]["approved"] and rows[c]["closed_reason"] is None


def test_dashboard_page_is_never_cached():
    from fastapi.testclient import TestClient
    r = TestClient(app_module.app).get("/")
    assert "no-store" in r.headers.get("cache-control", "")
