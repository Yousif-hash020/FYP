# NeuroProctor — System & AI Model Readiness Healthcheck
$ErrorActionPreference = "Continue"

Write-Host "=================================================================" -ForegroundColor Cyan
Write-Host "  NEUROPROCTOR THREE-SERVICE & AI MODEL HEALTHCHECK" -ForegroundColor Cyan
Write-Host "=================================================================" -ForegroundColor Cyan

# 1. Check AI Service (Port 8001)
Write-Host "`n[1] Checking Dedicated AI Inference Service (Port 8001)..." -ForegroundColor White
try {
    $aiHealth = Invoke-RestMethod -Uri "http://127.0.0.1:8001/internal/v1/health" -TimeoutSec 2
    $aiReady = Invoke-RestMethod -Uri "http://127.0.0.1:8001/internal/v1/ready" -TimeoutSec 3
    Write-Host "  Process Health:   $($aiHealth.status)" -ForegroundColor Green
    Write-Host "  Readiness Status: $($aiReady.status) on $($aiReady.device)" -ForegroundColor Green
    Write-Host "  VRAM Allocated:   $($aiReady.vram_allocated_mb) MB / $($aiReady.vram_total_mb) MB" -ForegroundColor Green
    Write-Host "  Enrolled Biometrics: $($aiReady.enrolled_templates) templates" -ForegroundColor Green
    Write-Host "  Model Status Breakdown:" -ForegroundColor Cyan
    foreach ($m in $aiReady.models.PSObject.Properties) {
        $mObj = $m.Value
        $color = if ($mObj.loaded) { "Green" } else { "Red" }
        Write-Host "    - $($m.Name): $(if ($mObj.loaded) {'LOADED'} else {'FAILED'}) ($($mObj.device), $($mObj.latency_ms)ms)" -ForegroundColor $color
    }
} catch {
    Write-Host "  [NOT RUNNING / IN-PROCESS ONLY] AI Service on 8001 not reachable. ($($_.Exception.Message))" -ForegroundColor Yellow
}

# 2. Check Backend API (Port 8000)
Write-Host "`n[2] Checking Business Backend API (Port 8000)..." -ForegroundColor White
try {
    $backendReady = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health/ready" -TimeoutSec 2
    Write-Host "  Backend Status: $($backendReady.status) ($($backendReady.service))" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] Backend on 8000 not reachable: $($_.Exception.Message)" -ForegroundColor Red
}

# 3. Check Frontend Portal (Port 5173)
Write-Host "`n[3] Checking Frontend Portal (Port 5173)..." -ForegroundColor White
try {
    $frontend = Invoke-WebRequest -Uri "http://127.0.0.1:5173" -UseBasicParsing -TimeoutSec 2
    Write-Host "  Frontend Portal: HTTP $($frontend.StatusCode) OK" -ForegroundColor Green
} catch {
    Write-Host "  [ERROR] Frontend on 5173 not reachable: $($_.Exception.Message)" -ForegroundColor Red
}

Write-Host "`n=================================================================" -ForegroundColor Cyan
