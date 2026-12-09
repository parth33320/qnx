# start-local.ps1 - Runs Red-Green TDD suite, launches QNX-Gate FastAPI server, and opens the dashboard.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PYTHONPATH = "."
if (-not $env:DEMO_MODE) {
    $env:DEMO_MODE = "1"
}

Write-Host "=== Step 1: Running QNX-Gate Unit, Integration & Playwright E2E Tests ===" -ForegroundColor Cyan
pytest -v

Write-Host "=== Step 2: Launching QNX-Gate Control Plane at http://127.0.0.1:8000 ===" -ForegroundColor Green
Start-Process "http://127.0.0.1:8000"
python -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000 --reload