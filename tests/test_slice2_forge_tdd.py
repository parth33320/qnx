"""
tests/test_slice2_forge_tdd.py - Red-Green TDD Suite for Slice 2 (Codegeist 2026 Forge + Rovo Bridge).
Verifies:
1. QNX-Gate stays 100% self-contained when JIRA_WEBHOOK_URL is unset.
2. When JIRA_WEBHOOK_URL is configured, chaos regression emits a structured Forge webhook payload.
3. Forge app manifest.yml declares valid Jira trigger, Rovo Agent, Rovo Action, and MCP modules.
"""
import os
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
import pytest
from fastapi.testclient import TestClient

os.environ["DEMO_MODE"] = "1"


def test_unit_forge_payload_formatting():
    """UNIT: Formats QNX regression telemetry into an Atlassian Jira/Rovo context payload."""
    from host_dashboard.server.forge_bridge import build_forge_incident_payload

    telemetry = {
        "profile": "automotive",
        "label": "Automotive SDV Cockpit & ADAS",
        "safety_proc": "safety_cluster",
        "deadline_us": 16000,
        "max_latency_us": 49600,
        "recall_risk_usd": "$650M Recall Exposure",
        "status": "BLOCKED",
        "culprit": {"pid": 204, "name": "driver_cam_ai", "cpu_pct": 95.4, "priority": 24, "runmask": "0x01"},
    }
    payload = build_forge_incident_payload(telemetry)
    assert payload["event"] == "QNX_SAFETY_REGRESSION"
    assert "Automotive SDV" in payload["summary"]
    assert payload["metrics"]["max_latency_us"] == 49600
    assert payload["metrics"]["deadline_us"] == 16000
    assert payload["culprit"]["name"] == "driver_cam_ai"


def test_integration_webhook_optional_and_non_blocking():
    """INTEGRATION: Chaos endpoint works with no webhook URL, and posts cleanly when configured."""
    from host_dashboard.server.app import app

    client = TestClient(app)

    # 1. With no JIRA_WEBHOOK_URL, chaos endpoint succeeds locally with zero external calls
    with patch.dict(os.environ, {"JIRA_WEBHOOK_URL": ""}):
        res = client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})
        assert res.status_code == 200
        assert res.json()["status"] == "BLOCKED"
        assert res.json()["forge_synced"] is False

    # 2. With JIRA_WEBHOOK_URL set, chaos endpoint dispatches webhook payload
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.return_value = {"issueKey": "QNX-101"}
    mock_post = AsyncMock(return_value=mock_resp)

    with patch.dict(os.environ, {"JIRA_WEBHOOK_URL": "https://atlassian.net"}), \
         patch("httpx.AsyncClient.post", mock_post):
        res2 = client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"})
        assert res2.status_code == 200
        assert res2.json()["forge_synced"] is True
        assert mock_post.called


def test_forge_manifest_and_handler_structure():
    """STRUCTURAL: Verifies Codegeist 2026 Forge manifest.yml and Rovo/MCP handlers exist."""
    root = Path(__file__).resolve().parent.parent / "qnx-gate-forge"
    manifest = (root / "manifest.yml").read_text(encoding="utf-8")
    handler = (root / "src" / "index.js").read_text(encoding="utf-8")

    # Required Codegeist modules: webtrigger, jira:issuePanel, rovo:agent, rovo:action, rovo:mcp
    assert "webtrigger:" in manifest
    assert "jira:issuePanel:" in manifest
    assert "rovo:agent:" in manifest
    assert "action:" in manifest
    assert "rovo:mcp:" in manifest

    # Verify JS handlers match manifest function keys
    assert "export async function onQnxWebhook" in handler
    assert "export async function approveQnxPolicy" in handler


def test_integration_hitl_approval_transitions_jira_to_done():
    """INTEGRATION: Step 2 saves Jira issueKey and Step 4 HITL approval posts QNX_POLICY_APPROVED to move it to Done."""
    from host_dashboard.server.app import app

    client = TestClient(app)
    posted_payloads = []

    async def fake_post(self, url, json=None, **kwargs):
        posted_payloads.append(json)
        resp = MagicMock(status_code=200)
        resp.json.return_value = {"issueKey": "QNX-777"}
        return resp

    with patch.dict(os.environ, {"JIRA_WEBHOOK_URL": "https://atlassian.net"}), \
         patch("httpx.AsyncClient.post", fake_post):
        chaos = client.post("/api/chaos/inject", json={"profile": "automotive", "mode": "cpu_starvation"}).json()
        assert chaos["jira_issue_key"] == "QNX-777"

        opt = client.post("/api/optimize", json={"profile": "automotive", "ai_mode": "hybrid"}).json()
        approved = client.post("/api/hitl/approve", json={"proposal_id": opt["proposal_id"]}).json()

        assert approved["status"] == "APPROVED"
        assert approved["jira_issue_key"] == "QNX-777"
        assert approved["jira_transitioned_done"] is True
        assert posted_payloads[-1]["event"] == "QNX_POLICY_APPROVED"
        assert posted_payloads[-1]["issueKey"] == "QNX-777"
