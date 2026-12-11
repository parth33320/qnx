# start-local.ps1 - Zero-config 1-click launcher for Windows judges
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PYTHONPATH = "."
if (-not $env:DEMO_MODE) { $env:DEMO_MODE = "1" }

Write-Host "=== 1/3 Installing lightweight dependencies ===" -ForegroundColor Cyan
pip install -q fastapi uvicorn httpx pytest

Write-Host "=== 2/3 Running QNX-Gate Automated Verification Suite ===" -ForegroundColor Cyan
pytest -v -k "not browser"

Write-Host "=== 3/3 Opening QNX-Gate Dashboard at http://127.0.0.1:8000 ===" -ForegroundColor Green
Start-Process "http://127.0.0.1:8000"
python -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000
