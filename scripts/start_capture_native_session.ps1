[CmdletBinding()]
param(
    [ValidateRange(60, 1800)][int]$DurationSeconds = 1800,
    [switch]$Worker,
    [string]$SessionDirectory
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$nativeRoot = Join-Path $projectRoot 'artifacts\recovery\native-capture'
$pythonPath = Join-Path $projectRoot 'apps\api\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    throw 'The pinned project Python environment is required.'
}

if (-not $Worker) {
    $portsInUse = @()
    foreach ($port in @(4175, 8010)) {
        $client = New-Object System.Net.Sockets.TcpClient
        try {
            if ($client.ConnectAsync('127.0.0.1', $port).Wait(1000) -and $client.Connected) {
                $portsInUse += $port
            }
        } catch {
            # A refused connection means this loopback fixture port is free.
        } finally {
            $client.Dispose()
        }
    }
    if ($portsInUse.Count -gt 0) { throw 'Ports 4175/8010 are busy. Finish the existing fixture first.' }
    $sessionName = [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [Guid]::NewGuid().ToString('N').Substring(0, 8)
    $SessionDirectory = Join-Path $nativeRoot $sessionName
    New-Item -ItemType Directory -Path $SessionDirectory -Force | Out-Null
    $arguments = @(
        '-NoProfile', '-File', ('"' + $PSCommandPath + '"'), '-Worker',
        '-DurationSeconds', $DurationSeconds,
        '-SessionDirectory', ('"' + $SessionDirectory + '"')
    )
    $process = Start-Process -FilePath 'powershell.exe' -ArgumentList $arguments `
        -WorkingDirectory $projectRoot -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $SessionDirectory 'stdout.log') `
        -RedirectStandardError (Join-Path $SessionDirectory 'stderr.log')
    [PSCustomObject]@{ WorkerPid = $process.Id; SessionDirectory = $SessionDirectory; NativeAcceptance = 'PENDING_HUMAN_OBSERVATIONS' }
    return
}

$resolvedDirectory = [IO.Path]::GetFullPath($SessionDirectory)
$expectedPrefix = [IO.Path]::GetFullPath($nativeRoot) + [IO.Path]::DirectorySeparatorChar
if (-not $resolvedDirectory.StartsWith($expectedPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Worker artifacts must stay in the native-capture workspace directory.'
}
$statePath = Join-Path $resolvedDirectory 'session.json'
$utf8 = New-Object System.Text.UTF8Encoding($false)
$state = [ordered]@{
    status = 'STARTING_OR_RUNNING'
    started_utc = [DateTime]::UtcNow.ToString('o')
    worker_pid = $PID
    launcher_sha256 = (Get-FileHash -LiteralPath $PSCommandPath -Algorithm SHA256).Hash.ToLowerInvariant()
    duration_seconds = $DurationSeconds
    sprint_acceptance = $false
    human_matrix = 'PENDING_RECORDED_OBSERVATIONS'
}
Push-Location -LiteralPath $projectRoot
$exitCode = 1
try {
    $state.source_commit = (& git rev-parse HEAD).Trim()
    [IO.File]::WriteAllText($statePath, ($state | ConvertTo-Json), $utf8)
    $env:PATH = (Join-Path $env:APPDATA 'Python\Python314\Scripts') + ';' + $env:PATH
    $env:NP_CAPTURE_MANUAL_DURATION_SECONDS = [string]$DurationSeconds
    # The helper stays hidden; Playwright's native browser and Inspector are visible.
    # Windows PowerShell wraps benign native stderr as error records; use the
    # process exit code for the runner outcome, not warning-stream formatting.
    $ErrorActionPreference = 'Continue'
    & $pythonPath -u scripts/authorization_integration.py --mode capture-manual
    $exitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = 'Stop'
    $state.status = if ($exitCode -eq 0) { 'RUNNER_COMPLETED_NOT_NATIVE_ACCEPTANCE' } else { 'FAILED_NOT_NATIVE_ACCEPTANCE' }
    $state.exit_code = $exitCode
    $state.finished_utc = [DateTime]::UtcNow.ToString('o')
    [IO.File]::WriteAllText($statePath, ($state | ConvertTo-Json), $utf8)
    Pop-Location
}
exit $exitCode
