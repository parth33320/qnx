"""
audit_store.py - Lightweight SQLite Observability & Audit Trace Store (Layer 13).
Records every agent diagnosis, sandbox retry attempt, and human approval decision.
"""
import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List

def _db_path() -> str:
    return os.environ.get("QNX_AUDIT_DB", "qnx_audit.db")

def _conn() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path())
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_traces (
            proposal_id TEXT PRIMARY KEY,
            profile TEXT NOT NULL,
            before_us INTEGER NOT NULL,
            after_us INTEGER NOT NULL,
            deadline_us INTEGER NOT NULL,
            attempts_json TEXT NOT NULL,
            fix_json TEXT NOT NULL,
            approved INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    # Older databases do not have approved_at yet: add it without losing data.
    cols = {r[1] for r in conn.execute("PRAGMA table_info(audit_traces)").fetchall()}
    if "approved_at" not in cols:
        conn.execute("ALTER TABLE audit_traces ADD COLUMN approved_at TEXT")
    # "rejected" (a person said no) or "replaced" (a person approved another fix for the same problem).
    if "closed_reason" not in cols:
        conn.execute("ALTER TABLE audit_traces ADD COLUMN closed_reason TEXT")
    if "closed_at" not in cols:
        conn.execute("ALTER TABLE audit_traces ADD COLUMN closed_at TEXT")
    conn.commit()
    return conn

def save_proposal_trace(
    proposal_id: str,
    profile: str,
    before_us: int,
    after_us: int,
    deadline_us: int,
    attempts: List[Dict[str, Any]],
    fix: Dict[str, Any],
) -> None:
    conn = _conn()
    try:
        conn.execute(
            """
            INSERT OR REPLACE INTO audit_traces
            (proposal_id, profile, before_us, after_us, deadline_us, attempts_json, fix_json, approved, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                proposal_id,
                profile,
                int(before_us),
                int(after_us),
                int(deadline_us),
                json.dumps(attempts),
                json.dumps(fix),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

def mark_proposal_approved(proposal_id: str) -> None:
    conn = _conn()
    try:
        conn.execute(
            "UPDATE audit_traces SET approved = 1, approved_at = ? WHERE proposal_id = ?",
            (datetime.now(timezone.utc).isoformat(), proposal_id),
        )
        conn.commit()
    finally:
        conn.close()

def mark_proposal_closed(proposal_id: str, reason: str) -> None:
    """Records that a waiting fix was rejected by a person, or replaced by another approved fix."""
    conn = _conn()
    try:
        conn.execute(
            "UPDATE audit_traces SET closed_reason = ?, closed_at = ? WHERE proposal_id = ? AND approved = 0",
            (str(reason), datetime.now(timezone.utc).isoformat(), proposal_id),
        )
        conn.commit()
    finally:
        conn.close()

def list_audit_traces(limit: int = 20) -> List[Dict[str, Any]]:
    conn = _conn()
    try:
        rows = conn.execute(
            "SELECT proposal_id, profile, before_us, after_us, deadline_us, attempts_json, fix_json, approved, created_at, approved_at, closed_reason, closed_at "
            "FROM audit_traces ORDER BY created_at DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        return [
            {
                "proposal_id": r[0],
                "profile": r[1],
                "before_us": r[2],
                "after_us": r[3],
                "deadline_us": r[4],
                "attempts": json.loads(r[5]),
                "fix": json.loads(r[6]),
                "approved": bool(r[7]),
                "created_at": r[8],
                "approved_at": r[9],
                "closed_reason": r[10],
                "closed_at": r[11],
            }
            for r in rows
        ]
    finally:
        conn.close()