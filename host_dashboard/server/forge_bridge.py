"""
forge_bridge.py - Optional Atlassian Forge Webtrigger emitter for Codegeist 2026.
Creates a Jira Bug on Step 2 regression and transitions it to Done on Step 4 HITL approval.
When JIRA_WEBHOOK_URL is unset, all calls are no-ops so QNX judges need zero Atlassian setup.
"""
import os
from typing import Any, Dict, Optional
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


async def notify_forge_webhook(telemetry: Dict[str, Any]) -> Optional[str]:
    """Sends QNX regression context to Atlassian Forge webtrigger and returns created Jira issueKey."""
    webhook_url = os.environ.get("JIRA_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return None

    payload = build_forge_incident_payload(telemetry)
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(webhook_url, json=payload)
            if resp.status_code >= 300:
                return None
            try:
                data = resp.json()
                if isinstance(data, dict) and data.get("issueKey"):
                    return str(data["issueKey"])
            except Exception:
                pass
            return "SYNCED"
    except Exception:
        return None


async def notify_forge_approval(
    issue_key: Optional[str],
    proposal_id: str,
    profile: str,
    after_latency_us: int,
) -> bool:
    """Notifies Forge webtrigger on Step 4 HITL approval to transition the Jira issue to Done."""
    webhook_url = os.environ.get("JIRA_WEBHOOK_URL", "").strip()
    if not webhook_url or not issue_key or issue_key == "SYNCED":
        return False

    payload = {
        "event": "QNX_POLICY_APPROVED",
        "issueKey": issue_key,
        "proposalId": proposal_id,
        "profile": profile,
        "after_latency_us": int(after_latency_us),
    }
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(webhook_url, json=payload)
            return resp.status_code < 300
    except Exception:
        return False
