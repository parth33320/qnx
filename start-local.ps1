# QNX-Gate local launcher (Windows).
#   .\start-local.ps1              Live QNX if possible, otherwise demo mode
#   .\start-local.ps1 -SkipTests   Same, without running the test suite first
#   .\start-local.ps1 -Demo        Force zero-hardware demo mode (no QNX)
#   .\start-local.ps1 -NoSandbox   Live prod QNX only; sandbox step uses the offline twin
#
# Live mode: uses a QNX 8.0 VM already listening on 127.0.0.1:2222, or boots one
# from the mkqnximage output (default: %USERPROFILE%\qnx-vm\output). A second VM on
# port 2223 is booted from a copy of the disk as the pre-prod sandbox.
param(
    [string]$QnxImage = "",
    [string]$DiskImage = "",
    [switch]$Demo,
    [switch]$NoSandbox,
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONPATH = "."
$ProdPort = 2222
$SandboxPort = 2223

function Find-First([string[]]$Paths) {
    foreach ($p in $Paths) { if ($p -and (Test-Path $p)) { return (Resolve-Path $p).Path } }
    return $null
}

function Test-QnxSsh([int]$Port) {
    $ErrorActionPreference = "Continue"
    $out = & ssh -c aes128-ctr -m hmac-sha2-256 -o BatchMode=yes -o ConnectTimeout=3 -o StrictHostKeyChecking=no `
        -o UserKnownHostsFile=/dev/null -o LogLevel=QUIET -p $Port root@127.0.0.1 "uname -sr" 2>$null
    return ($LASTEXITCODE -eq 0 -and "$out" -match "QNX")
}

function Wait-QnxSsh([int]$Port, [int]$Seconds = 120) {
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if (Test-QnxSsh $Port) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}

function Start-QnxVm([string]$Name, [int]$Port, [string]$Disk, [string]$DiskFormat) {
    $qemu = (Get-Command "qemu-system-x86_64" -ErrorAction SilentlyContinue).Source
    if (-not $qemu) { $qemu = "C:\Program Files\qemu\qemu-system-x86_64.exe" }
    if (-not (Test-Path $qemu)) { Write-Warning "QEMU not found (winget install SoftwareFreedomConservancy.QEMU)."; return $false }
    $vmArgs = @(
        "-smp", "4", "-m", "1G", "-cpu", "max",
        "-kernel", "`"$QnxImage`"",
        "-netdev", "user,id=net0,hostfwd=tcp:127.0.0.1:${Port}-:22",
        "-device", "virtio-net-pci,netdev=net0",
        "-display", "none"
    )
    if ($Disk) { $vmArgs += @("-drive", "`"file=$Disk,if=ide,id=drv0,format=$DiskFormat`"") }
    Start-Process -FilePath $qemu -ArgumentList $vmArgs -WindowStyle Hidden | Out-Null
    Write-Host "  Booting $Name QNX VM on 127.0.0.1:$Port ..." -ForegroundColor Gray
    return $true
}

Write-Host "=== QNX-Gate Local Launcher ===" -ForegroundColor Cyan

$live = $false
if (-not $Demo) {
    $vmDir = Join-Path $env:USERPROFILE "qnx-vm\output"
    if (-not $QnxImage) { $QnxImage = Find-First @("$vmDir\ifs.bin", "$vmDir\ifs-x86_64.bin") }
    if (-not $DiskImage) { $DiskImage = Find-First @("$vmDir\disk-qemu.vmdk", "$vmDir\disk-x86_64.vmdk") }

    # --- Prod QNX VM (port 2222) ---
    if (Test-QnxSsh $ProdPort) {
        Write-Host "[OK] Prod QNX already running on 127.0.0.1:$ProdPort" -ForegroundColor Green
        $live = $true
    } elseif ($QnxImage) {
        if (Start-QnxVm "prod" $ProdPort $DiskImage "vmdk") { $live = Wait-QnxSsh $ProdPort }
        if ($live) { Write-Host "[OK] Prod QNX booted on 127.0.0.1:$ProdPort" -ForegroundColor Green }
        else { Write-Warning "Prod QNX did not answer on SSH." }
    }

    # --- Sandbox QNX VM (port 2223), booted from a copy of the disk ---
    if ($live -and -not $NoSandbox) {
        if (Test-QnxSsh $SandboxPort) {
            Write-Host "[OK] Sandbox QNX already running on 127.0.0.1:$SandboxPort" -ForegroundColor Green
        } elseif ($QnxImage) {
            $sandboxDisk = $null
            $flat = if ($DiskImage) { Join-Path (Split-Path $DiskImage) "disk-qemu" } else { $null }
            if ($flat -and (Test-Path $flat)) {
                $sandboxDisk = Join-Path $env:TEMP "qnx_gate_sandbox_disk.img"
                Copy-Item $flat $sandboxDisk -Force
            }
            if (Start-QnxVm "sandbox" $SandboxPort $sandboxDisk "raw") {
                if (Wait-QnxSsh $SandboxPort) { Write-Host "[OK] Sandbox QNX booted on 127.0.0.1:$SandboxPort" -ForegroundColor Green }
                else { Write-Warning "Sandbox QNX did not answer; the sandbox step will use the offline twin." }
            }
        }
    }
}

if ($live) {
    $env:DEMO_MODE = "0"
    $env:QNX_HOST = "127.0.0.1";         $env:QNX_PORT = "$ProdPort"; $env:QNX_USER = "root"
    $env:QNX_PROD_HOST = "127.0.0.1";    $env:QNX_PROD_PORT = "$ProdPort"
    $env:QNX_SANDBOX_HOST = "127.0.0.1"; $env:QNX_SANDBOX_PORT = "$SandboxPort"
    Write-Host "Mode: LIVE QNX 8.0 (dashboard badge shows 'QNX 8.0 QEMU Live')" -ForegroundColor Green
} else {
    Write-Host "Mode: DEMO (no QNX VM found; numbers are simulated)" -ForegroundColor Yellow
    $env:DEMO_MODE = "1"
}

# --- 1/3 Python environment + dependencies ---
# Native tools (pip, pytest, uvicorn) write notes to stderr; Windows PowerShell 5.1
# must not turn those into terminating errors. Exit codes are checked instead.
$ErrorActionPreference = "Continue"
Write-Host "=== 1/3 Installing lightweight dependencies ===" -ForegroundColor Cyan
if (-not (Test-Path ".venv\Scripts\python.exe")) { python -m venv .venv }
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
& $py -m pip install -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency install failed." }

# --- 2/3 Tests (always in demo mode, so they never touch the QNX VMs) ---
if (-not $SkipTests) {
    Write-Host "=== 2/3 Running QNX-Gate Automated Verification Suite ===" -ForegroundColor Cyan
    $saved = $env:DEMO_MODE; $env:DEMO_MODE = "1"
    & $py -m pytest -q -k "not browser"
    if ($LASTEXITCODE -ne 0) { Write-Warning "Some tests failed; starting the dashboard anyway." }
    $env:DEMO_MODE = $saved
}

# --- 3/3 Dashboard ---
Write-Host "=== 3/3 Launching QNX-Gate Dashboard at http://127.0.0.1:8000 ===" -ForegroundColor Cyan
Start-Job { Start-Sleep 3; Start-Process "http://127.0.0.1:8000" } | Out-Null
& $py -m uvicorn host_dashboard.server.app:app --host 127.0.0.1 --port 8000
