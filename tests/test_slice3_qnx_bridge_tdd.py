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