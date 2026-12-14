"""
qnx_bridge.py - Windows 11 <-> QNX 8.0 QEMU SSH Bridge.
Deploys compiled QNX binaries, triggers chaos_workload, collects tracelogger + safety_cluster
microsecond metrics, and applies native QNX core pinning (`on -C`) and priority (`-p`) fixes.
"""
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


def _qnx_target_configured() -> bool:
    # In DEMO_MODE=1, never attempt live SSH even if QNX_HOST is set
    if os.environ.get("DEMO_MODE") == "1":
        return False
    return bool(os.environ.get("QNX_HOST", "").strip())


def _ssh_base_args() -> List[str]:
    return [
        "-c", "aes128-ctr",
        "-m", "hmac-sha2-256",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
    ]


def _exec_ssh(remote_cmd: str, timeout: int = 15, port: Optional[str] = None) -> Tuple[int, str, str]:
    """Executes a command on QNX 8.0 QEMU using Windows OpenSSH."""
    host = os.environ.get("QNX_HOST", "127.0.0.1").strip()
    port = str(port or os.environ.get("QNX_PORT", "2222")).strip()
    user = os.environ.get("QNX_USER", "root").strip()

    cmd = [
        "ssh",
        *_ssh_base_args(),
        "-o", "ConnectTimeout=5",
        "-p", port,
        f"{user}@{host}",
        remote_cmd,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def deploy_qnx_artifacts(qnx_target_dir: Optional[Path] = None, port: Optional[str] = None) -> bool:
    """Streams compiled QNX 8.0 binaries and trace_collector.sh to /tmp on QEMU via SSH."""
    if not _qnx_target_configured():
        return False

    base = qnx_target_dir or (Path(__file__).resolve().parents[2] / "qnx-target")
    host = os.environ.get("QNX_HOST", "127.0.0.1").strip()
    port = str(port or os.environ.get("QNX_PORT", "2222")).strip()
    user = os.environ.get("QNX_USER", "root").strip()

    files = [base / "safety_cluster", base / "chaos_workload", base / "trace_collector.sh"]
    existing = [f for f in files if f.exists()]
    if not existing:
        return False

    try:
        for p in existing:
            data = p.read_bytes()
            if p.suffix == ".sh":
                data = data.replace(b"\r\n", b"\n")
            stream_cmd = [
                "ssh",
                *_ssh_base_args(),
                "-o", "ConnectTimeout=5",
                "-p", port,
                f"{user}@{host}",
                f"cat > /tmp/{p.name}",
            ]
            res = subprocess.run(stream_cmd, input=data, capture_output=True, timeout=15)
            if res.returncode != 0:
                return False

        rc, _, _ = _exec_ssh("chmod +x /tmp/safety_cluster /tmp/chaos_workload /tmp/trace_collector.sh", port=port)
        return rc == 0
    except Exception:
        return False


def parse_qnx_probe_output(stdout: str, contender_name: str = "driver_cam_ai") -> Dict[str, Any]:
    """Parses JSON timing metrics and kernel trace event counts from QNX 8.0 stdout."""
    metrics: Dict[str, Any] = {"pid": 0, "deadline_us": 16000, "max_latency_us": 0, "misses": 0}
    trace_events = 0
    uname = ""
    contender = {"pid": 0, "name": contender_name, "cpu_pct": 10.0, "priority": 10, "runmask": "0x03"}

    for line in (stdout or "").splitlines():
        s = line.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                metrics.update(json.loads(s))
            except json.JSONDecodeError:
                pass
        elif s.startswith("QNX_UNAME="):
            uname = s.split("=", 1)[1].strip()  # e.g. "QNX noname 8.0.0 ... x86pc x86_64"
        elif s.startswith("TRACE_EVENTS="):
            trace_events = int(s.split("=", 1)[1] or 0)
        elif s.startswith("CONTENDER_PID="):
            m = re.search(r"CONTENDER_PID=(\d+)\s+CONTENDER_CPU=([\d.]+)\s+CONTENDER_PRIO=(\d+)", s)
            if m:
                contender["pid"] = int(m.group(1))
                contender["cpu_pct"] = float(m.group(2))
                contender["priority"] = int(m.group(3))
            pol = re.search(r"CONTENDER_SCHED=([a-z]+)", s)
            if pol:
                contender["sched"] = pol.group(1)  # e.g. "sporadic" when a CPU budget is active
            mask = re.search(r"CONTENDER_RUNMASK=(0x[0-9a-fA-F]+)", s)
            if mask:
                contender["runmask"] = f"0x{int(mask.group(1), 16):02x}"

    result = {
        "pid": metrics["pid"],
        "deadline_us": metrics["deadline_us"],
        "max_latency_us": metrics["max_latency_us"],
        "misses": metrics["misses"],
        "trace_events": trace_events,
        "contenders": [contender],
    }
    # Newer safety_cluster builds also report min/avg latency (used for real jitter).
    for key in ("min_latency_us", "avg_latency_us", "elapsed_us"):
        if key in metrics:
            result[key] = metrics[key]
    # Each real check's lateness in µs (newest safety_cluster builds), for the per-check chart.
    samples = metrics.get("samples_us")
    if isinstance(samples, list):
        result["samples_us"] = [int(v) for v in samples[:200] if isinstance(v, (int, float))]
    if uname:
        result["qnx_uname"] = uname
        parts = uname.split()
        if len(parts) >= 3 and parts[0] == "QNX":
            result["qnx_version"] = parts[2]
    return result


def run_qnx_probe(deadline_us: int, contender_name: str) -> Optional[Dict[str, Any]]:
    """Runs trace_collector.sh on live QNX 8.0 QEMU when QNX_HOST is configured."""
    if not _qnx_target_configured():
        return None
    try:
        rc, out, _ = _exec_ssh(f"/tmp/trace_collector.sh {int(deadline_us)} 30", timeout=15)
        if rc != 0:
            return None
        res = parse_qnx_probe_output(out, contender_name=contender_name)
        res["raw"] = (out or "").strip()[-2000:]  # exactly what QNX printed, shown in the dashboard as proof
        return res
    except Exception:
        return None


def start_qnx_chaos(priority: int = 24, seconds: int = 120, mode: str = "cpu_burn") -> bool:
    """Starts chaos_workload pinned to Core 0 (`on -C 0`) on QNX 8.0 QEMU."""
    if not _qnx_target_configured():
        return False
    try:
        safe_mode = mode if mode in ("cpu_burn", "mem_stream", "micro_burst") else "cpu_burn"
        cmd = (
            f"slay -f -Q chaos_workload 2>/dev/null; "
            f"on -C 0 -p {int(priority)} /tmp/chaos_workload {int(priority)} {int(seconds)} {safe_mode} >/dev/null 2>&1 &"
        )
        rc, _, _ = _exec_ssh(cmd, timeout=10)
        return rc == 0
    except Exception:
        return False


def stop_qnx_chaos() -> bool:
    """Stops the "bad update" program (chaos_workload) on the QNX VMs, so the demo can start over."""
    if not _qnx_target_configured():
        return False
    ok = True
    ports = [os.environ.get("QNX_PORT", "2222").strip(), os.environ.get("QNX_SANDBOX_PORT", "").strip()]
    for port in [p for p in ports if p.isdigit() and p != "1"]:
        try:
            rc, _, _ = _exec_ssh("slay -f -Q chaos_workload 2>/dev/null; true", timeout=10, port=port)
            ok = ok and rc == 0
        except Exception:
            ok = False
    return ok


def build_qnx_apply_command(
    target_pid: int,
    new_priority: int,
    cpu_runmask: str,
    contender_bin: str = "/tmp/chaos_workload",
    budget_pct: Optional[int] = None,
) -> str:
    """Builds the native QNX 8.0 command to isolate contender onto Core 1 at safe priority.
    With budget_pct, the APS-style CPU budget is enforced with QNX sporadic scheduling."""
    from qnx_sandbox_executor import sporadic_priority_arg
    core_id = 1 if cpu_runmask.lower() in ("0x02", "0x2") else 0
    prio_arg = sporadic_priority_arg(new_priority, budget_pct) if budget_pct is not None else str(int(new_priority))
    return (
        f"slay -f -Q {int(target_pid)} 2>/dev/null; "
        f"slay -f -Q chaos_workload 2>/dev/null; "
        f"on -C {core_id} -p {prio_arg} {contender_bin} {int(new_priority)} 15 >/dev/null 2>&1 &"
    )


def apply_qnx_remediation(fix: Dict[str, Any]) -> bool:
    """Applies the AI-generated QNX scheduling/runmask policy live on QEMU."""
    if not _qnx_target_configured():
        return False
    try:
        cmd = build_qnx_apply_command(
            target_pid=int(fix.get("target_pid", 0)),
            new_priority=int(fix.get("new_priority", 10)),
            cpu_runmask=str(fix.get("cpu_runmask", "0x02")),
            budget_pct=fix.get("aps_budget_pct"),
        )
        rc, _, _ = _exec_ssh(cmd, timeout=10)
        return rc == 0
    except Exception:
        return False
