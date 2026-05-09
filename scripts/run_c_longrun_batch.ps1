param(
    [int]$Runs = 10,
    [string]$Config = ".\config\runtime\c100.longrun.yaml",
    [switch]$DryRun,
    [int]$DelaySeconds = 0
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

$CompetitionDir = Join-Path $ProjectRoot "examples\shumo_agent\competition\2025"
$CProblemName = "C" + [char]0x9898
$CProblemDir = Get-ChildItem -LiteralPath $CompetitionDir -Directory |
    Where-Object { $_.Name -eq $CProblemName } |
    Select-Object -First 1
if ($null -eq $CProblemDir) {
    throw "Cannot find C problem directory under $CompetitionDir"
}

$LogDir = Join-Path $CProblemDir.FullName "outputs\c100_longrun\batch_logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$SummaryPath = Join-Path $LogDir "batch_summary.tsv"
if (-not (Test-Path $SummaryPath)) {
    "timestamp`tsegment`tmode`texit_code`tlog" | Set-Content -Encoding UTF8 $SummaryPath
}

for ($Segment = 1; $Segment -le $Runs; $Segment++) {
    $StartedAt = Get-Date -Format "yyyyMMdd-HHmmss"
    $Mode = if ($DryRun) { "dry-run" } else { "run" }
    $LogPath = Join-Path $LogDir ("segment_{0:D2}_{1}_{2}.log" -f $Segment, $Mode, $StartedAt)

    Write-Host ""
    Write-Host "[freeecode-batch] segment $Segment/$Runs"
    Write-Host "[freeecode-batch] mode: $Mode"
    Write-Host "[freeecode-batch] config: $Config"
    Write-Host "[freeecode-batch] log: $LogPath"

    $CommandArgs = @("run", "freeecode", "--config", $Config)
    if ($DryRun) {
        $CommandArgs += "--dry-run"
    }

    $StdoutPath = "$LogPath.stdout"
    $StderrPath = "$LogPath.stderr"
    Remove-Item -LiteralPath $StdoutPath, $StderrPath -ErrorAction SilentlyContinue

    $Process = Start-Process `
        -FilePath "uv" `
        -ArgumentList $CommandArgs `
        -WorkingDirectory $ProjectRoot `
        -NoNewWindow `
        -Wait `
        -PassThru `
        -RedirectStandardOutput $StdoutPath `
        -RedirectStandardError $StderrPath
    $ExitCode = $Process.ExitCode

    $StdoutText = if (Test-Path $StdoutPath) {
        Get-Content -LiteralPath $StdoutPath -Raw -Encoding UTF8
    } else {
        ""
    }
    $StderrText = if (Test-Path $StderrPath) {
        Get-Content -LiteralPath $StderrPath -Raw -Encoding UTF8
    } else {
        ""
    }

    $Combined = @()
    if ($StdoutText) {
        $Combined += "[stdout]"
        $Combined += $StdoutText.TrimEnd()
    }
    if ($StderrText) {
        $Combined += "[stderr]"
        $Combined += $StderrText.TrimEnd()
    }
    $Combined -join [Environment]::NewLine | Set-Content -LiteralPath $LogPath -Encoding UTF8
    Remove-Item -LiteralPath $StdoutPath, $StderrPath -ErrorAction SilentlyContinue

    if ($StdoutText) {
        Write-Host $StdoutText.TrimEnd()
    }
    if ($StderrText) {
        Write-Host $StderrText.TrimEnd() -ForegroundColor Yellow
    }

    $Timestamp = Get-Date -Format "o"
    "$Timestamp`t$Segment`t$Mode`t$ExitCode`t$LogPath" | Add-Content -Encoding UTF8 $SummaryPath

    if ($ExitCode -ne 0) {
        Write-Error "[freeecode-batch] segment $Segment failed with exit code $ExitCode. Stop."
        exit $ExitCode
    }

    if ($DelaySeconds -gt 0 -and $Segment -lt $Runs) {
        Start-Sleep -Seconds $DelaySeconds
    }
}

Write-Host ""
Write-Host "[freeecode-batch] completed $Runs segment(s)."
Write-Host "[freeecode-batch] summary: $SummaryPath"

