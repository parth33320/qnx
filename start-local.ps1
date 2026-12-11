# start-local.ps1 - One-command launcher (auto-detects live QNX 8.0 QEMU on port 2222)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$env:PYTHONPATH = "."
$qnxUp = Get-NetTCPConnection -LocalPort 2222 -State Listen -ErrorAction SilentlyContinue
if ($qnxUp) {
    $env:DEMO_MODE = "0"
    $env:QNX_HOST = "127.0.0.1"
    $env:QNX_PORT = "2222"
    $env:QNX_USER = "root"
    Write-Host "=== Live QNX 8.0 QEMU detected on port 2222 ===" -ForegroundColor Green
} else {
    $env:DEMO_MODE = "1"
    Write-Host "=== Running in Zero-Hardware Deterministic Twin mode ===" -ForegroundColor Yellow
}

Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue
}

python -c "import fastapi, uvicorn, httpx, pytest" 2>$null
if ($LASTEXITCODE -ne 0) { pip install -q -r requirements.txt }

Start-Process "http://127.0.0.1:8000"
python -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000
