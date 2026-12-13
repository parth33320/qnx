param(
    [string]$QnxImage = "$env:USERPROFILE\qnx-vm\output\ifs-x86_64.bin",
    [string]$DiskImage = "$env:USERPROFILE\qnx-vm\output\disk-x86_64.vmdk",
    [switch]$LaunchBackend = $true
)

$ErrorActionPreference = "Stop"

Write-Host "=== QNX-Gate Dual-Environment Launcher ===" -ForegroundColor Cyan
Write-Host "1) Prod QEMU VM      -> SSH Port 2222 (4 real vCPUs)" -ForegroundColor Green
Write-Host "2) Sandbox QEMU VM   -> SSH Port 2223 (4 real vCPUs)" -ForegroundColor Yellow

if (-not (Test-Path $QnxImage)) {
    Write-Warning "QNX IFS image not found at $QnxImage. Update -QnxImage path if stored elsewhere."
} else {
    # Launch Prod VM on port 2222
    $prodArgs = @(
        "-smp", "4",
        "-m", "512M",
        "-kernel", $QnxImage,
        "-netdev", "user,id=netprod,hostfwd=tcp::2222-:22",
        "-device", "virtio-net-pci,netdev=netprod",
        "-nographic"
    )
    if (Test-Path $DiskImage) {
        $prodCopy = "$env:TEMP\qnx_prod_disk.vmdk"
        Copy-Item $DiskImage $prodCopy -Force
        $prodArgs += @("-drive", "file=$prodCopy,if=virtio,format=vmdk")
    }
    Start-Process -FilePath "qemu-system-x86_64" -ArgumentList $prodArgs -WindowStyle Minimized
    Write-Host "[OK] Prod QEMU started on localhost:2222" -ForegroundColor Green

    # Launch Pre-Prod Sandbox VM on port 2223
    $sandboxArgs = @(
        "-smp", "4",
        "-m", "512M",
        "-kernel", $QnxImage,
        "-netdev", "user,id=netsandbox,hostfwd=tcp::2223-:22",
        "-device", "virtio-net-pci,netdev=netsandbox",
        "-nographic"
    )
    if (Test-Path $DiskImage) {
        $sandboxCopy = "$env:TEMP\qnx_sandbox_disk.vmdk"
        Copy-Item $DiskImage $sandboxCopy -Force
        $sandboxArgs += @("-drive", "file=$sandboxCopy,if=virtio,format=vmdk")
    }
    Start-Process -FilePath "qemu-system-x86_64" -ArgumentList $sandboxArgs -WindowStyle Minimized
    Write-Host "[OK] Pre-Prod Sandbox QEMU started on localhost:2223" -ForegroundColor Yellow
}

$env:QNX_PROD_HOST = "127.0.0.1"
$env:QNX_PROD_PORT = "2222"
$env:QNX_SANDBOX_HOST = "127.0.0.1"
$env:QNX_SANDBOX_PORT = "2223"

if ($LaunchBackend -and (Test-Path "app.py")) {
    Write-Host "Starting QNX-Gate FastAPI / Dashboard backend..." -ForegroundColor Cyan
    python app.py
}
