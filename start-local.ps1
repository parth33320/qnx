param(
    [string]$QnxImage = "",
    [int]$Port = 8000,
    [switch]$SkipTests = $false
)

$ErrorActionPreference = "Stop"
$env:PYTHONPATH = "."
if (-not $env:DEMO_MODE) { $env:DEMO_MODE = "1" }

Write-Host "=== 1/3 Installing lightweight dependencies ===" -ForegroundColor Cyan
python -m pip install -q -r requirements.txt

if (-not $SkipTests) {
    Write-Host "=== 2/3 Running QNX-Gate Automated Verification Suite ===" -ForegroundColor Cyan
    python -m pytest -v -k "not browser"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# Auto-locate QNX 8.0 QEMU image if not explicitly passed
if (-not $QnxImage) {
    $found = Get-ChildItem -Path $env:USERPROFILE -Recurse -Include "ifs-x86_64.bin","qnx800*.img","*qnx*x86_64*.bin" -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { $QnxImage = $found.FullName }
}

if ($QnxImage -and (Test-Path $QnxImage) -and (Get-Command "qemu-system-x86_64" -ErrorAction SilentlyContinue)) {
    Write-Host "Booting Dual QNX 8.0 QEMU VMs (-smp 4): Prod (2222) + Pre-Prod Sandbox (2223)..." -ForegroundColor Green
    Start-Process "qemu-system-x86_64" -ArgumentList @("-smp","4","-m","512M","-kernel",$QnxImage,"-netdev","user,id=netprod,hostfwd=tcp::2222-:22","-device","virtio-net-pci,netdev=netprod","-nographic") -WindowStyle Minimized
    Start-Process "qemu-system-x86_64" -ArgumentList @("-smp","4","-m","512M","-kernel",$QnxImage,"-netdev","user,id=netsb,hostfwd=tcp::2223-:22","-device","virtio-net-pci,netdev=netsb","-nographic") -WindowStyle Minimized
    $env:QNX_HOST = "127.0.0.1"
    $env:QNX_PORT = "2222"
    $env:QNX_SANDBOX_PORT = "2223"
} else {
    Write-Host "QNX QEMU image not auto-started (running in local Twin/Bridge mode; pass -QnxImage <path> to boot VMs)." -ForegroundColor Yellow
}

Write-Host "=== 3/3 Launching QNX-Gate Dashboard at http://127.0.0.1:8000 ===" -ForegroundColor Cyan
Start-Job -ScriptBlock { Start-Sleep -Seconds 2; Start-Process "http://127.0.0.1:8000" } | Out-Null
python -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port $Port