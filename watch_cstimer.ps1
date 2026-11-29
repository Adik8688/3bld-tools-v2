<#
.SYNOPSIS
    Watches the Downloads folder for csTimer CSV exports and runs the pipeline.

.DESCRIPTION
    When a csTimerExport_YYYYMMDD_HHMMSS.csv appears after the watcher has
    started, it is moved to src\input_data\csvs (only the latest one),
    then "python -m src.app" is run with the venv interpreter.
    The watcher exits once a new export has been processed successfully.
    Keep this script in the repository root.

.EXAMPLE
    .\watch_cstimer.ps1 -Install     # start automatically at every logon (and start now)
    .\watch_cstimer.ps1 -Uninstall   # remove from startup
    .\watch_cstimer.ps1              # run in this window (Ctrl+C to stop)
    .\watch_cstimer.ps1 -Once        # import the latest export already there and exit
#>
param(
    [string]$DownloadsDir = 'C:\Users\ADR\Downloads',
    [string]$PythonExe,
    [int]$PollSeconds = 10,
    [int]$RetrySeconds = 300,
    [switch]$Once,
    [switch]$Install,
    [switch]$Uninstall
)

$RepoRoot = $PSScriptRoot
$InputDir = Join-Path $RepoRoot 'src\input_data\csvs'
$LogDir = Join-Path $RepoRoot 'logs'
$LogFile = Join-Path $LogDir 'watch_cstimer.log'
# Exists while imported data still has to be processed successfully
$PendingFile = Join-Path $LogDir 'pipeline.pending'

# csTimer name, optionally with the " (1)" suffix browsers add to duplicates
$NamePattern = '^csTimerExport_(\d{8}_\d{6})( \(\d+\))?\.csv$'
$RequiredColumns = 'Time', 'Comment', 'Scramble', 'Date', 'P.1', 'P.2'

function Write-Log([string]$Message) {
    $line = '{0}  {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    Add-Content -Path $LogFile -Value $line -Encoding UTF8
}

function Find-Python {
    foreach ($venv in 'venv', '.venv', 'src\venv') {
        $candidate = Join-Path $RepoRoot "$venv\Scripts\python.exe"
        if (Test-Path $candidate) { return $candidate }
    }
}

function Get-ExportStamp([string]$Name) {
    if ($Name -match $NamePattern) { return $Matches[1] }
}

function Get-Exports {
    Get-ChildItem -Path $DownloadsDir -File -Filter 'csTimerExport_*.csv' -ErrorAction SilentlyContinue |
        Where-Object { Get-ExportStamp $_.Name }
}

# The latest of the exports that were not there when the watcher started
function Get-NewExport {
    Get-Exports |
        Where-Object { -not $script:Existing.Contains($_.Name) } |
        Sort-Object { Get-ExportStamp $_.Name } |
        Select-Object -Last 1
}

# False while the browser is still writing the file
function Test-FileReady($File) {
    try {
        $before = (Get-Item -LiteralPath $File.FullName -ErrorAction Stop).Length
        Start-Sleep -Seconds 2
        $stream = [IO.File]::Open($File.FullName, 'Open', 'Read', 'Read')
        $after = $stream.Length
        $stream.Close()
        return ($after -gt 0) -and ($after -eq $before)
    }
    catch { return $false }
}

# The pipeline needs two-phase timing; a file without it would break every run
function Test-ExportColumns($File) {
    $header = Get-Content -LiteralPath $File.FullName -TotalCount 1
    $columns = "$header" -split ';'
    return -not ($RequiredColumns | Where-Object { $columns -notcontains $_ })
}

function Move-NewExport {
    $file = Get-NewExport
    if (-not $file -or -not (Test-FileReady $file)) { return }

    if (-not (Test-ExportColumns $file)) {
        if ($script:Rejected.Add($file.FullName)) {
            Write-Log "Skipped $($file.Name): missing columns ($($RequiredColumns -join ', '))"
        }
        return
    }

    $name = "csTimerExport_$(Get-ExportStamp $file.Name).csv"
    $target = Join-Path $InputDir $name
    if (Test-Path -LiteralPath $target) { return }

    try {
        # Mark first, so an interruption cannot lose the run
        New-Item -ItemType File -Path $PendingFile -Force -ErrorAction Stop | Out-Null
        Move-Item -LiteralPath $file.FullName -Destination $target -ErrorAction Stop
        Write-Log "Moved $($file.Name)"
    }
    catch { Write-Log "Could not move $($file.Name): $_" }
}

function Invoke-Pipeline {
    Write-Log 'Running pipeline...'
    $env:PYTHONUTF8 = '1'
    Push-Location $RepoRoot
    try {
        & $PythonExe -m src.app 2>&1 | ForEach-Object { Write-Log "  $_" }
        $code = $LASTEXITCODE
    }
    catch {
        Write-Log "  $_"
        $code = 1
    }
    finally { Pop-Location }

    if ($code -eq 0) {
        Remove-Item -LiteralPath $PendingFile -ErrorAction SilentlyContinue
        Write-Log 'Pipeline finished.'
        return $true
    }
    Write-Log "Pipeline failed (exit code $code). Retrying in $RetrySeconds s."
    return $false
}

# --- startup registration --------------------------------------------------

if ($Install -or $Uninstall) {
    $shortcutPath = Join-Path ([Environment]::GetFolderPath('Startup')) 'csTimer watcher.lnk'

    if ($Uninstall) {
        Remove-Item -LiteralPath $shortcutPath -ErrorAction SilentlyContinue
        Write-Host 'Removed from startup. A running watcher stops at the next logoff.'
        return
    }
}

if (-not $PythonExe) { $PythonExe = Find-Python }
if (-not $PythonExe -or -not (Test-Path $PythonExe)) {
    Write-Error "venv python not found. Create it in $RepoRoot or pass -PythonExe."
    exit 1
}

if ($Install) {
    $arguments = '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass ' +
        "-File `"$PSCommandPath`" -DownloadsDir `"$DownloadsDir`" -PythonExe `"$PythonExe`""

    $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcutPath)
    $shortcut.TargetPath = 'powershell.exe'
    $shortcut.Arguments = $arguments
    $shortcut.WorkingDirectory = $RepoRoot
    $shortcut.WindowStyle = 7   # minimised
    $shortcut.Save()

    Start-Process -FilePath $shortcutPath
    Write-Host "Installed: $shortcutPath"
    Write-Host "Log: $LogFile"
    return
}

# --- watch loop ------------------------------------------------------------

New-Item -ItemType Directory -Path $InputDir, $LogDir -Force | Out-Null

$mutex = New-Object Threading.Mutex($false, 'cstimer-watcher')
try { $owned = $mutex.WaitOne(0) }
catch [Threading.AbandonedMutexException] { $owned = $true }
if (-not $owned) {
    Write-Host 'The watcher is already running.'
    return
}

$script:Rejected = New-Object 'System.Collections.Generic.HashSet[string]'
$nextRun = Get-Date
$newExport = $false   # an export was imported since the watcher started

# Exports already in Downloads are ignored (except with -Once)
$script:Existing = New-Object 'System.Collections.Generic.HashSet[string]'
if (-not $Once) {
    Get-Exports | ForEach-Object { [void]$script:Existing.Add($_.Name) }
}

try {
    Write-Log "Watching $DownloadsDir"
    while ($true) {
        $seen = (Get-ChildItem -LiteralPath $InputDir -File).Count
        Move-NewExport
        $added = (Get-ChildItem -LiteralPath $InputDir -File).Count -gt $seen
        if ($added) { $newExport = $true }

        # Run at once for new files; after a failure wait before retrying
        if ((Test-Path $PendingFile) -and ($added -or (Get-Date) -ge $nextRun)) {
            if (-not (Invoke-Pipeline)) { $nextRun = (Get-Date).AddSeconds($RetrySeconds) }
            # Done for this session. Finishing a run left over from an earlier
            # one does not count: today's export is still to come.
            elseif ($newExport) { break }
        }

        if ($Once) { break }
        Start-Sleep -Seconds $PollSeconds
    }
}
finally {
    $mutex.ReleaseMutex()
    $mutex.Dispose()
}
