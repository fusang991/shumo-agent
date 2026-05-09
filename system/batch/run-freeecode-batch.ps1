param(
    [string]$ConfigFile = ".\config\user\batch.json",
    [int]$Segments = 0,
    [switch]$DryRun,
    [int]$DelaySeconds = -1
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $ProjectRoot

function Resolve-BatchConfigPath {
    param([string]$Path)

    if ([System.IO.Path]::IsPathRooted($Path)) {
        return (Resolve-Path -LiteralPath $Path).Path
    }

    $Candidates = @(
        (Join-Path (Get-Location) $Path),
        (Join-Path $PSScriptRoot $Path),
        (Join-Path $ProjectRoot $Path)
    )

    foreach ($Candidate in $Candidates) {
        if (Test-Path -LiteralPath $Candidate) {
            return (Resolve-Path -LiteralPath $Candidate).Path
        }
    }

    throw "Cannot find batch config: $Path"
}

function Get-OptionalValue {
    param(
        [object]$Object,
        [string]$Name,
        [object]$DefaultValue
    )

    if ($null -ne $Object.PSObject.Properties[$Name]) {
        return $Object.$Name
    }
    return $DefaultValue
}

function Resolve-RepoPath {
    param([string]$Path)

    if ([System.IO.Path]::IsPathRooted($Path)) {
        return $Path
    }
    return (Join-Path $ProjectRoot $Path)
}

function Resolve-StepConfigPath {
    param(
        [string]$Path,
        [string]$BatchConfigDirectory
    )

    if ([System.IO.Path]::IsPathRooted($Path)) {
        return (Resolve-Path -LiteralPath $Path).Path
    }

    $Candidates = @(
        (Join-Path $BatchConfigDirectory $Path),
        (Join-Path $ProjectRoot $Path)
    )

    foreach ($Candidate in $Candidates) {
        if (Test-Path -LiteralPath $Candidate) {
            return (Resolve-Path -LiteralPath $Candidate).Path
        }
    }

    throw "Cannot find runtime config: $Path"
}

function Add-SummaryLine {
    param(
        [string]$Path,
        [string]$Line
    )

    for ($Attempt = 1; $Attempt -le 10; $Attempt++) {
        try {
            $Line | Add-Content -LiteralPath $Path -Encoding UTF8
            return
        } catch {
            if ($Attempt -eq 10) {
                throw
            }
            Start-Sleep -Milliseconds (100 * $Attempt)
        }
    }
}

$BatchConfigPath = Resolve-BatchConfigPath -Path $ConfigFile
$BatchConfigDirectory = Split-Path -Parent $BatchConfigPath
$BatchConfig = Get-Content -LiteralPath $BatchConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
$DefaultUserBatchConfigPath = Resolve-BatchConfigPath -Path ".\config\user\batch.json"

$BatchName = [string](Get-OptionalValue -Object $BatchConfig -Name "name" -DefaultValue "freeecode_batch")
$Label = [string](Get-OptionalValue -Object $BatchConfig -Name "label" -DefaultValue "freeecode-batch")
$ConfiguredSegments = [int](Get-OptionalValue -Object $BatchConfig -Name "segments" -DefaultValue 10)
$ConfiguredDelaySeconds = [int](Get-OptionalValue -Object $BatchConfig -Name "delay_seconds" -DefaultValue 0)
$SessionsPerSegment = [int](Get-OptionalValue -Object $BatchConfig -Name "sessions_per_segment" -DefaultValue 10)
$SegmentCount = if ($Segments -gt 0) { $Segments } else { $ConfiguredSegments }
$PauseSeconds = if ($DelaySeconds -ge 0) { $DelaySeconds } else { $ConfiguredDelaySeconds }

if ($SegmentCount -lt 1) {
    throw "segments must be at least 1"
}
if ($null -eq $BatchConfig.steps -or $BatchConfig.steps.Count -lt 1) {
    throw "batch config must define at least one step"
}

Write-Host "[$Label] batch config: $BatchConfigPath"
if ($BatchConfigPath -ne $DefaultUserBatchConfigPath) {
    Write-Host "[$Label] note: this is not the default config/user/batch.json profile." -ForegroundColor Yellow
}

$LogDir = Resolve-RepoPath -Path ([string]$BatchConfig.log_dir)
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$SummaryPath = Join-Path $LogDir "batch_summary.tsv"
if (-not (Test-Path -LiteralPath $SummaryPath)) {
    "timestamp`tbatch`tsegment`tstep`tmode`tconfig`texit_code`tlog" | Set-Content -LiteralPath $SummaryPath -Encoding UTF8
}

function Invoke-FreeecodeStep {
    param(
        [int]$Segment,
        [int]$StepIndex,
        [int]$StepCount,
        [object]$Step
    )

    $StepName = [string](Get-OptionalValue -Object $Step -Name "name" -DefaultValue ("step_{0:D2}" -f $StepIndex))
    $RuntimeConfigInput = [string]$Step.config
    if ([string]::IsNullOrWhiteSpace($RuntimeConfigInput)) {
        throw "step $StepName is missing config"
    }
    $RuntimeConfig = Resolve-StepConfigPath -Path $RuntimeConfigInput -BatchConfigDirectory $BatchConfigDirectory

    $StartedAt = Get-Date -Format "yyyyMMdd-HHmmss-fff"
    $Mode = if ($DryRun) { "dry-run" } else { "run" }
    $RunSuffix = [guid]::NewGuid().ToString("N").Substring(0, 8)
    $LogPath = Join-Path $LogDir ("segment_{0:D2}_step_{1:D2}_{2}_{3}_{4}_{5}.log" -f $Segment, $StepIndex, $StepName, $Mode, $StartedAt, $RunSuffix)
    if (Test-Path -LiteralPath $LogPath) {
        $LogPath = Join-Path $LogDir ("segment_{0:D2}_step_{1:D2}_{2}_{3}_{4}_{5}.log" -f $Segment, $StepIndex, $StepName, $Mode, $StartedAt, [guid]::NewGuid().ToString("N"))
    }

    Write-Host ""
    Write-Host "[$Label] batch: $BatchName"
    Write-Host "[$Label] segment $Segment/$SegmentCount ($SessionsPerSegment sessions per segment)"
    Write-Host "[$Label] step $StepIndex/${StepCount}: $StepName"
    Write-Host "[$Label] mode: $Mode"
    Write-Host "[$Label] config input: $RuntimeConfigInput"
    Write-Host "[$Label] config resolved: $RuntimeConfig"
    Write-Host "[$Label] log: $LogPath"

    $CommandArgs = @("run", "freeecode", "--config", $RuntimeConfig)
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

    $StdoutText = if (Test-Path -LiteralPath $StdoutPath) {
        Get-Content -LiteralPath $StdoutPath -Raw -Encoding UTF8
    } else {
        ""
    }
    $StderrText = if (Test-Path -LiteralPath $StderrPath) {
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
    Add-SummaryLine -Path $SummaryPath -Line "$Timestamp`t$BatchName`t$Segment`t$StepName`t$Mode`t$RuntimeConfig`t$ExitCode`t$LogPath"

    if ($ExitCode -ne 0) {
        Write-Error "[$Label] segment $Segment step $StepName failed with exit code $ExitCode. Stop."
        exit $ExitCode
    }
}

$Steps = @($BatchConfig.steps)
$StepCount = $Steps.Count

for ($Segment = 1; $Segment -le $SegmentCount; $Segment++) {
    for ($StepIndex = 1; $StepIndex -le $StepCount; $StepIndex++) {
        Invoke-FreeecodeStep -Segment $Segment -StepIndex $StepIndex -StepCount $StepCount -Step $Steps[$StepIndex - 1]
    }

    if ($PauseSeconds -gt 0 -and $Segment -lt $SegmentCount) {
        Start-Sleep -Seconds $PauseSeconds
    }
}

Write-Host ""
Write-Host "[$Label] completed $SegmentCount segment(s)."
Write-Host "[$Label] summary: $SummaryPath"
