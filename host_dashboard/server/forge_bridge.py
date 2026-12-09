"""
forge_bridge.py - Optional Atlassian Forge Webtrigger emitter for Codegeist 2026.
When JIRA_WEBHOOK_URL is unset, all calls are no-ops so QNX judges need zero Atlassian setup.
"""
import os
from typing import Any, Dict
import httpx


def build_forge_incident_payload(telemetry: Dict[str, Any]) -> Dict[str, Any]:
    """Formats QNX 8.0 timing violation metrics into a structured payload for Forge + Rovo."""
    culprit = telemetry.get("culprit") or {}
    return {
        "event": "QNX_SAFETY_REGRESSION",
        "profile": telemetry.get("profile", "automotive"),
        "summary": (
            f"[QNX-Gate] {telemetry.get('label', 'Real-Time')} Deadline Missed: "
            f"{telemetry.get('max_latency_us')}us > {telemetry.get('deadline_us')}us"
        ),
        "risk": telemetry.get("recall_risk_usd", "High Safety Risk"),
        "metrics": {
            "safety_proc": telemetry.get("safety_proc"),
            "deadline_us": telemetry.get("deadline_us"),
            "max_latency_us": telemetry.get("max_latency_us"),
        },
        "culprit": {
            "pid": culprit.get("pid"),
            "name": culprit.get("name"),
            "cpu_pct": culprit.get("cpu_pct"),
            "priority": culprit.get("priority"),
            "runmask": culprit.get("runmask"),
        },
    }


async def notify_forge_webhook(telemetry: Dict[str, Any]) -> bool:
    """Sends QNX regression context to Atlassian Forge webtrigger if JIRA_WEBHOOK_URL is configured."""
    webhook_url = os.environ.get("JIRA_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return False

    payload = build_forge_incident_payload(telemetry)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(webhook_url, json=payload)
            return resp.status_code < 300
    except Exception:
        return False