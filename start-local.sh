#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

export PYTHONPATH="."
export DEMO_MODE="${DEMO_MODE:-1}"

echo "=== 1/3 Installing lightweight dependencies ==="
pip install -q fastapi uvicorn httpx pytest

echo "=== 2/3 Running QNX-Gate Automated Verification Suite ==="
pytest -v -k "not browser"

echo "=== 3/3 Launching QNX-Gate Dashboard at http://127.0.0.1:8000 ==="
(sleep 1 && (open "http://127.0.0.1:8000" 2>/dev/null || xdg-open "http://127.0.0.1:8000" 2>/dev/null || true)) &
python3 -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000
