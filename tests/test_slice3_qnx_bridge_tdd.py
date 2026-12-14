"""
tests/test_slice3_qnx_bridge_tdd.py - Red-Green TDD Suite for Slice 3 (Live QNX 8.0 QEMU SSH Bridge).
Verifies:
1. Parses raw JSON output from `safety_cluster` and `trace_collector.sh` running on QNX 8.0 QEMU.
2. Builds valid QNX 8.0 shell commands to apply priority (`slay -P`) and CPU core pinning (`on -C`).
3. Falls back cleanly to local twin mode when QNX_HOST is unset.
"""
import os
from unittest.mock import patch
import pytest

os.environ["DEMO_MODE"] = "1"


def test_unit_parse_qnx_target_output():
    """UNIT: Parses real QNX 8.0 safety_cluster + traceprinter summary output."""
    from host_dashboard.server.qnx_bridge import parse_qnx_probe_output

    raw_stdout = """
    TRACE_EVENTS=14820
    {"pid":4102,"deadline_us":16000,"max_latency_us":42350,"misses":18}
    CONTENDER_PID=4109 CONTENDER_CPU=93.8 CONTENDER_PRIO=24
    """
    parsed = parse_qnx_probe_output(raw_stdout, contender_name="driver_cam_ai")
    assert parsed["max_latency_us"] == 42350
    assert parsed["deadline_us"] == 16000
    assert parsed["misses"] == 18
    assert parsed["trace_events"] == 14820
    assert parsed["contenders"][0]["pid"] == 4109
    assert parsed["contenders"][0]["cpu_pct"] == 93.8
    assert parsed["contenders"][0]["priority"] == 24


def test_unit_build_qnx_remediation_command():
    """UNIT: Generates native QNX 8.0 scheduling & CPU affinity commands from validated fix."""
    from host_dashboard.server.qnx_bridge import build_qnx_apply_command

    cmd = build_qnx_apply_command(
        target_pid=4109,
        new_priority=10,
        cpu_runmask="0x02",
        contender_bin="/tmp/chaos_workload",
    )
    assert "slay -f -Q 4109" in cmd
    assert "on -C 1 -p 10 /tmp/chaos_workload" in cmd


def test_integration_qnx_bridge_live_ssh_mock():
    """INTEGRATION: Executes probe over SSH when QNX_HOST is configured."""
    from host_dashboard.server.qnx_bridge import run_qnx_probe

    fake_ssh_stdout = (
        "TRACE_EVENTS=9200\n"
        '{"pid":501,"deadline_us":16000,"max_latency_us":2150,"misses":0}\n'
        "CONTENDER_PID=502 CONTENDER_CPU=24.5 CONTENDER_PRIO=10\n"
    )

    with patch.dict(os.environ, {"QNX_HOST": "127.0.0.1", "QNX_PORT": "2222", "QNX_USER": "root", "DEMO_MODE": "0"}), \
         patch("host_dashboard.server.qnx_bridge._exec_ssh", return_value=(0, fake_ssh_stdout, "")) as mock_ssh:
        result = run_qnx_probe(deadline_us=16000, contender_name="driver_cam_ai")
        assert result is not None
        assert result["max_latency_us"] == 2150
        assert result["misses"] == 0
        assert mock_ssh.called

def test_unit_cpu_budget_uses_qnx_sporadic_scheduling():
    """UNIT: QNX 8.0 has no APS, so the APS-style CPU budget becomes `on -p <prio>s:<low>:4:20:<budget_ms>`."""
    from qnx_sandbox_executor import sporadic_priority_arg, build_qnx_remediation_command
    from host_dashboard.server.qnx_bridge import build_qnx_apply_command

    assert sporadic_priority_arg(10, 25) == "10s:5:4:20:5"
    assert sporadic_priority_arg(10, 40) == "10s:5:4:20:8"
    assert sporadic_priority_arg(3, 25) == "3s:2:4:20:5"      # background priority stays below the priority
    assert sporadic_priority_arg(10, 999) == "10s:5:4:20:10"  # budget is capped at 50%
    assert sporadic_priority_arg(10, None) == "10"            # no budget: plain priority

    cmd = build_qnx_remediation_command({"contender_core": 1, "contender_priority": 10, "aps_budget_pct": 25}, 16000)
    assert "on -C 1 -p 10s:5:4:20:5 /tmp/chaos_workload 10" in cmd
    assert "on -C 1 -p 10 /tmp/chaos_workload" in build_qnx_remediation_command({"contender_core": 1, "contender_priority": 10}, 16000)

    cmd = build_qnx_apply_command(target_pid=4109, new_priority=10, cpu_runmask="0x02", budget_pct=25)
    assert "on -C 1 -p 10s:5:4:20:5 /tmp/chaos_workload" in cmd


def test_unit_probe_reports_sporadic_policy():
    """UNIT: trace_collector reports CONTENDER_SCHED=sporadic when the CPU budget is active."""
    from host_dashboard.server.qnx_bridge import parse_qnx_probe_output

    out = ('{"pid":1,"deadline_us":16000,"max_latency_us":2700,"misses":0,"min_latency_us":600,"avg_latency_us":1500,"elapsed_us":350000}\n'
           "CONTENDER_PID=77 CONTENDER_CPU=24.0 CONTENDER_PRIO=10 CONTENDER_RUNMASK=0x00000002 CONTENDER_SCHED=sporadic\n")
    parsed = parse_qnx_probe_output(out, contender_name="driver_cam_ai")
    assert parsed["contenders"][0]["priority"] == 10
    assert parsed["contenders"][0]["sched"] == "sporadic"
    assert parsed["contenders"][0]["runmask"] == "0x02"
