# NeuroProctor — Stop All Services (Gracefully terminate ports 8001, 8000, 5173)

Write-Host "Gracefully stopping NeuroProctor services..." -ForegroundColor Yellow

$ports = @(8001, 8000, 5173)
foreach ($port in $ports) {
    try {
        $conns = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        if ($conns) {
            $pids = $conns | Select-Object -ExpandProperty OwningProcess -Unique
            foreach ($p in $pids) {
                if ($p -gt 0) {
                    Write-Host "  Stopping PID $p on port $port..." -ForegroundColor Gray
                    Stop-Process -Id $p -Force -ErrorAction SilentlyContinue
                }
            }
            Write-Host "  [OK] Port $port released." -ForegroundColor Green
        } else {
            Write-Host "  Port $port is not running." -ForegroundColor DarkGray
        }
    } catch {
        Write-Host "  Error checking port ${port}: $_" -ForegroundColor DarkRed
    }
}

Write-Host "All NeuroProctor services stopped." -ForegroundColor Green
