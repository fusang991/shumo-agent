param(
    [int]$Runs = 10,
    [string]$Config = ".\freeecode.c100.longrun.config.yaml",
    [switch]$DryRun,
    [int]$DelaySeconds = 0
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

$CompetitionDir = Join-Path $ProjectRoot "competition\2025"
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

    $Args = @("run", ".\phase2\freeecode.py", "--config", $Config)
    if ($DryRun) {
        $Args += "--dry-run"
    }

    & uv @Args 2>&1 | Tee-Object -FilePath $LogPath
    $ExitCode = $LASTEXITCODE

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
