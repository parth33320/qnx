param(
    [string]$QnxImage = "$env:USERPROFILE\qnx-vm\output\ifs-x86_64.bin",
    [string]$DiskImage = "$env:USERPROFILE\qnx-vm\output\disk-x86_64.vmdk",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = "."

Write-Host "=== QNX-Gate Local Launcher ===" -ForegroundColor Cyan

# --- Optional: live QNX 8.0 QEMU VMs (only if a QNX image is present) ---
if ((Test-Path $QnxImage) -and (Get-Command "qemu-system-x86_64" -ErrorAction SilentlyContinue)) {
    function Start-QnxVm([string]$Name, [int]$Port) {
        $vmArgs = @(
            "-smp", "4", "-m", "512M",
            "-kernel", $QnxImage,
            "-netdev", "user,id=net$Name,hostfwd=tcp::$Port-:22",
            "-device", "virtio-net-pci,netdev=net$Name",
            "-nographic"
        )
        if (Test-Path $DiskImage) {
            $diskCopy = "$env:TEMP\qnx_${Name}_disk.vmdk"
            Copy-Item $DiskImage $diskCopy -Force
            $vmArgs += @("-drive", "file=$diskCopy,if=virtio,format=vmdk")
        }
        Start-Process -FilePath "qemu-system-x86_64" -ArgumentList $vmArgs -WindowStyle Minimized
        Write-Host "[OK] $Name QEMU started on localhost:$Port" -ForegroundColor Green
    }
    Start-QnxVm "prod" 2222
    Start-QnxVm "sandbox" 2223
    $env:QNX_PROD_HOST = "127.0.0.1";    $env:QNX_PROD_PORT = "2222"
    $env:QNX_SANDBOX_HOST = "127.0.0.1"; $env:QNX_SANDBOX_PORT = "2223"
} else {
    Write-Host "No QNX QEMU image found: running in zero-hardware demo mode." -ForegroundColor Yellow
    if (-not $env:DEMO_MODE) { $env:DEMO_MODE = "1" }
}

# --- 1/3 Python environment + dependencies ---
Write-Host "=== 1/3 Installing lightweight dependencies ===" -ForegroundColor Cyan
if (-not (Test-Path ".venv\Scripts\python.exe")) { python -m venv .venv }
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $py -m pip install -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency install failed." }

# --- 2/3 Tests ---
if (-not $SkipTests) {
    Write-Host "=== 2/3 Running QNX-Gate Automated Verification Suite ===" -ForegroundColor Cyan
    & $py -m pytest -q -k "not browser"
    if ($LASTEXITCODE -ne 0) { Write-Warning "Some tests failed; starting the dashboard anyway." }
}

# --- 3/3 Dashboard ---
Write-Host "=== 3/3 Launching QNX-Gate Dashboard at http://127.0.0.1:8000 ===" -ForegroundColor Cyan
Start-Job { Start-Sleep 2; Start-Process "http://127.0.0.1:8000" } | Out-Null
& $py -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000
