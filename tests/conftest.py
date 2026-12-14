"""Keeps tests away from the real History (qnx_audit.db) and AI lessons (lessons_learned.json).

Without this, every test run added fake "demo" entries to the History the dashboard shows.
Tests that need their own database still set QNX_AUDIT_DB themselves.
"""
import shutil
from pathlib import Path

import pytest

REAL_LESSONS = Path(__file__).resolve().parents[1] / "qnx-skill" / "lessons_learned.json"


@pytest.fixture(autouse=True)
def _isolated_history_and_lessons(tmp_path, monkeypatch):
    lessons = tmp_path / "lessons_learned.json"
    if REAL_LESSONS.exists():
        shutil.copy(REAL_LESSONS, lessons)  # same starting lessons, but changes stay in the temp copy
    monkeypatch.setenv("QNX_AUDIT_DB", str(tmp_path / "audit.db"))
    monkeypatch.setenv("QNX_LESSONS_PATH", str(lessons))  # for test servers started as a subprocess
    from host_dashboard.server import optimizer, app
    monkeypatch.setattr(optimizer, "DEFAULT_LESSONS_PATH", lessons)
    monkeypatch.setattr(app, "DEFAULT_LESSONS_PATH", lessons)
    yield
