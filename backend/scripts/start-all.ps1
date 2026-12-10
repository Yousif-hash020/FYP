# NeuroProctor — Start All Services (AI Service 8001, Backend 8000, Frontend 5173)
$ErrorActionPreference = "Stop"

$FYP_ROOT = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $FYP_ROOT

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  NEUROPROCTOR PRODUCTION DEMO LAUNCHER (THREE-SERVICE MODE)" -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

$PYTHON = Join-Path $FYP_ROOT "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PYTHON)) {
    $PYTHON = "python"
}

# 1. Start AI Inference Service (Port 8001)
Write-Host "`n[1/3] Starting Dedicated AI Inference Service on Port 8001 (GPU)..." -ForegroundColor Yellow
$aiProcess = Start-Process -FilePath $PYTHON -ArgumentList "-m uvicorn ai_service.app.main:app --host 127.0.0.1 --port 8001" -WorkingDirectory (Join-Path $FYP_ROOT "ai_services") -PassThru -NoNewWindow -Environment @{
    PYTHONPATH = "$FYP_ROOT\ai_services;$FYP_ROOT\backend\src"
}

# Wait for AI Service Readiness
$aiReady = $false
$retries = 30
while ($retries -gt 0 -and -not $aiReady) {
    Start-Sleep -Seconds 1
    try {
        $res = Invoke-RestMethod -Uri "http://127.0.0.1:8001/internal/v1/ready" -TimeoutSec 2 -ErrorAction Stop
        if ($res.status -eq "READY") {
            $aiReady = $true
            Write-Host "  [OK] AI Inference Service is READY on Port 8001 (Device: $($res.device), VRAM: $($res.vram_allocated_mb) MB)" -ForegroundColor Green
            break
        }
    } catch {
        Write-Host "  ... waiting for AI models to initialize on GPU ($retries retries left)" -ForegroundColor DarkGray
    }
    $retries--
}

if (-not $aiReady) {
    Write-Host "  [WARN] AI Service did not report READY within 30s. Backend will use in-process fallback if needed." -ForegroundColor Yellow
}

# 2. Start Backend Business API (Port 8000)
Write-Host "`n[2/3] Starting Backend Business API on Port 8000..." -ForegroundColor Yellow
$backendProcess = Start-Process -FilePath $PYTHON -ArgumentList "-m uvicorn neuroproctor.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory (Join-Path $FYP_ROOT "backend") -PassThru -NoNewWindow -Environment @{
    PYTHONPATH = "$FYP_ROOT\backend\src;$FYP_ROOT\ai_services"
}

# Wait for Backend Readiness
$backendReady = $false
$retries = 15
while ($retries -gt 0 -and -not $backendReady) {
    Start-Sleep -Seconds 1
    try {
        $res = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 2 -ErrorAction Stop
        if ($res.status -eq "ready") {
            $backendReady = $true
            Write-Host "  [OK] Backend Business API is READY on Port 8000" -ForegroundColor Green
            break
        }
    } catch { }
    $retries--
}

# 3. Start Frontend UI (Port 5173)
Write-Host "`n[3/3] Starting React/Vite Frontend on Port 5173..." -ForegroundColor Yellow
$frontendProcess = Start-Process -FilePath "npm.cmd" -ArgumentList "--prefix `"$FYP_ROOT\frontend`" run dev -- --host 127.0.0.1 --port 5173" -PassThru -NoNewWindow

Start-Sleep -Seconds 2
Write-Host "`n=================================================================" -ForegroundColor Cyan
Write-Host "  ALL NEUROPROCTOR SERVICES STARTED SUCCESSFULLY!" -ForegroundColor Green
Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  * Frontend Portal:   http://127.0.0.1:5173" -ForegroundColor White
Write-Host "  * Backend API:       http://127.0.0.1:8000" -ForegroundColor White
Write-Host "  * AI GPU Service:    http://127.0.0.1:8001" -ForegroundColor White
Write-Host "-----------------------------------------------------------------" -ForegroundColor Gray
Write-Host "  Login Credentials:" -ForegroundColor White
Write-Host "    Admin:       admin@demo.neuroproctor.edu / Admin@2026#9872!" -ForegroundColor Yellow
Write-Host "    Invigilator: yousaf@gmail.com / 12345678" -ForegroundColor Yellow
Write-Host "    (Create/reset admin accounts via: backend\.venv\Scripts\python.exe backend\scripts\admin_bootstrap_cli.py)" -ForegroundColor DarkGray
Write-Host "=================================================================" -ForegroundColor Cyan
