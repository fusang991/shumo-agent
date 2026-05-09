param(
    [int]$Runs = 10,
    [string]$Config = ".\freeecode.mcm2026b.longrun.config.yaml",
    [switch]$DryRun,
    [int]$DelaySeconds = 0
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

$CompetitionDir = Join-Path $ProjectRoot "competition"
$ProblemPdfItem = Get-ChildItem -LiteralPath $CompetitionDir -Recurse -File -Filter "2026_MCM_Problem_B.pdf" |
    Select-Object -First 1
if ($null -eq $ProblemPdfItem) {
    throw "Cannot find 2026_MCM_Problem_B.pdf under $CompetitionDir"
}
$ProblemPdf = $ProblemPdfItem.FullName
$ProblemDir = $ProblemPdfItem.Directory.FullName

$LogDir = Join-Path $ProblemDir "outputs\mcm2026b_longrun\batch_logs"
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
    Write-Host "[freeecode-mcm2026b-batch] segment $Segment/$Runs"
    Write-Host "[freeecode-mcm2026b-batch] mode: $Mode"
    Write-Host "[freeecode-mcm2026b-batch] config: $Config"
    Write-Host "[freeecode-mcm2026b-batch] log: $LogPath"

    $CommandArgs = @("run", ".\phase2\freeecode.py", "--config", $Config)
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
        Write-Error "[freeecode-mcm2026b-batch] segment $Segment failed with exit code $ExitCode. Stop."
        exit $ExitCode
    }

    if ($DelaySeconds -gt 0 -and $Segment -lt $Runs) {
        Start-Sleep -Seconds $DelaySeconds
    }
}

Write-Host ""
Write-Host "[freeecode-mcm2026b-batch] completed $Runs segment(s)."
Write-Host "[freeecode-mcm2026b-batch] summary: $SummaryPath"
