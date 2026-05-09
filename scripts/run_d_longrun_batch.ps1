param(
    [int]$Segments = 10,
    [string]$ModelConfig = ".\config\runtime\d-model.yaml",
    [string]$PaperConfig = ".\config\runtime\d-paper.yaml",
    [switch]$DryRun,
    [int]$DelaySeconds = 0
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $ProjectRoot

$CompetitionDir = Join-Path $ProjectRoot "examples\shumo_agent\competition\2025"
$DProblemName = "D" + [char]0x9898
$DProblemDir = Get-ChildItem -LiteralPath $CompetitionDir -Directory |
    Where-Object { $_.Name -eq $DProblemName } |
    Select-Object -First 1
if ($null -eq $DProblemDir) {
    throw "Cannot find D problem directory under $CompetitionDir"
}

$LogDir = Join-Path $DProblemDir.FullName "outputs\d_longrun\batch_logs"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$SummaryPath = Join-Path $LogDir "batch_summary.tsv"
if (-not (Test-Path $SummaryPath)) {
    "timestamp`tsegment`tstep`tmode`tconfig`texit_code`tlog" | Set-Content -Encoding UTF8 $SummaryPath
}

function Invoke-FreeecodeBlock {
    param(
        [int]$Segment,
        [int]$Step,
        [string]$StepName,
        [string]$ConfigPath
    )

    $StartedAt = Get-Date -Format "yyyyMMdd-HHmmss"
    $Mode = if ($DryRun) { "dry-run" } else { "run" }
    $LogPath = Join-Path $LogDir ("segment_{0:D2}_step_{1:D2}_{2}_{3}_{4}.log" -f $Segment, $Step, $StepName, $Mode, $StartedAt)

    Write-Host ""
    Write-Host "[freeecode-d-batch] segment $Segment/$Segments"
    Write-Host "[freeecode-d-batch] step $Step/4: $StepName"
    Write-Host "[freeecode-d-batch] mode: $Mode"
    Write-Host "[freeecode-d-batch] config: $ConfigPath"
    Write-Host "[freeecode-d-batch] log: $LogPath"

    $CommandArgs = @("run", "freeecode", "--config", $ConfigPath)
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
    "$Timestamp`t$Segment`t$StepName`t$Mode`t$ConfigPath`t$ExitCode`t$LogPath" | Add-Content -Encoding UTF8 $SummaryPath

    if ($ExitCode -ne 0) {
        Write-Error "[freeecode-d-batch] segment $Segment step $StepName failed with exit code $ExitCode. Stop."
        exit $ExitCode
    }
}

for ($Segment = 1; $Segment -le $Segments; $Segment++) {
    Invoke-FreeecodeBlock -Segment $Segment -Step 1 -StepName "modeling_1_4" -ConfigPath $ModelConfig
    Invoke-FreeecodeBlock -Segment $Segment -Step 2 -StepName "paper_5" -ConfigPath $PaperConfig
    Invoke-FreeecodeBlock -Segment $Segment -Step 3 -StepName "modeling_6_9" -ConfigPath $ModelConfig
    Invoke-FreeecodeBlock -Segment $Segment -Step 4 -StepName "paper_10" -ConfigPath $PaperConfig

    if ($DelaySeconds -gt 0 -and $Segment -lt $Segments) {
        Start-Sleep -Seconds $DelaySeconds
    }
}

Write-Host ""
Write-Host "[freeecode-d-batch] completed $Segments segment(s)."
Write-Host "[freeecode-d-batch] summary: $SummaryPath"

