[CmdletBinding()]
param(
    [switch]$PreflightOnly,
    [switch]$InstallFFmpeg
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$MinimumFreeBytes = 5GB
$RecommendedFreeBytes = 8GB

function Write-Section([string]$Title) {
    Write-Host ""
    Write-Host "========== $Title ==========" -ForegroundColor Cyan
}

function Get-AvailableBytes([string]$Path) {
    $FullPath = [System.IO.Path]::GetFullPath($Path)
    $DriveRoot = [System.IO.Path]::GetPathRoot($FullPath)
    if ([string]::IsNullOrWhiteSpace($DriveRoot) -or $DriveRoot.StartsWith('\\')) {
        throw "PokuAI installation and temporary folders must be on a local Windows drive. Invalid path: $FullPath"
    }
    $Drive = New-Object -TypeName System.IO.DriveInfo -ArgumentList $DriveRoot
    if (-not $Drive.IsReady) {
        throw "Storage drive is not ready: $DriveRoot"
    }
    return [int64]$Drive.AvailableFreeSpace
}

function Format-GiB([long]$Bytes) {
    return ('{0:N1} GiB' -f ($Bytes / 1GB))
}

function Refresh-ProcessPath {
    $MachinePath = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $UserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$UserPath;$MachinePath;$env:Path"
}

try {
    Write-Section "POKUAI WINDOWS INSTALLER"
    Write-Host "Project: $Root"

    if ($env:OS -ne 'Windows_NT') {
        throw "Run this installer in Windows PowerShell or PowerShell on Windows, not inside WSL/Linux."
    }

    $OsArch = [System.Runtime.InteropServices.RuntimeInformation]::OSArchitecture.ToString()
    if ($OsArch -notin @('X64', 'X86')) {
        throw "PokuAI Windows native installer currently targets Windows x64. Detected OS architecture: $OsArch"
    }
    if ($OsArch -ne 'X64') {
        throw "PokuAI requires 64-bit Windows (x64). Detected: $OsArch"
    }

    # Resolve a regular CPython interpreter. The Windows py launcher is supported as a fallback.
    $PythonExe = $null
    $PythonArgs = @()
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($PythonCommand) {
        $PythonExe = $PythonCommand.Source
    }
    else {
        $PyLauncher = Get-Command py -ErrorAction SilentlyContinue
        if ($PyLauncher) {
            $PythonExe = $PyLauncher.Source
            $PythonArgs = @('-3')
        }
    }
    if (-not $PythonExe) {
        throw "Python 3.11-3.14 (64-bit) was not found. Install Python from https://www.python.org/downloads/windows/ and enable the Python Launcher or PATH."
    }

    $PythonInfoJson = & $PythonExe @PythonArgs -c "import json,platform,sys; print(json.dumps({'major':sys.version_info.major,'minor':sys.version_info.minor,'bits':platform.architecture()[0],'machine':platform.machine(),'executable':sys.executable}))"
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to execute Python. Check the Python installation and PATH."
    }
    $PythonInfo = $PythonInfoJson | ConvertFrom-Json
    $PythonVersion = "$($PythonInfo.major).$($PythonInfo.minor)"
    if (($PythonInfo.major -ne 3) -or ($PythonInfo.minor -lt 11) -or ($PythonInfo.minor -ge 15)) {
        throw "PokuAI requires Python 3.11 through 3.14. Found $PythonVersion at $($PythonInfo.executable)"
    }
    if ($PythonInfo.bits -ne '64bit' -or $PythonInfo.machine -notin @('AMD64', 'x86_64')) {
        throw "PokuAI requires 64-bit x86 CPython. Found $($PythonInfo.bits), $($PythonInfo.machine)."
    }
    Write-Host "[OK] Python $PythonVersion (64-bit) - $($PythonInfo.executable)" -ForegroundColor Green

    # FFmpeg is a system dependency and must be available to both this shell and the installed CLI.
    Refresh-ProcessPath
    $FfmpegCommand = Get-Command ffmpeg -ErrorAction SilentlyContinue
    $FfprobeCommand = Get-Command ffprobe -ErrorAction SilentlyContinue
    if ((-not $FfmpegCommand -or -not $FfprobeCommand) -and $InstallFFmpeg) {
        $Winget = Get-Command winget -ErrorAction SilentlyContinue
        if (-not $Winget) {
            throw "winget was not found. Install FFmpeg manually, then reopen PowerShell."
        }
        Write-Host "Installing FFmpeg through winget..." -ForegroundColor Yellow
        & $Winget.Source install --exact --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements
        if ($LASTEXITCODE -ne 0) {
            throw "winget could not install FFmpeg. Install it manually with: winget install -e --id Gyan.FFmpeg"
        }
        Refresh-ProcessPath
        $FfmpegCommand = Get-Command ffmpeg -ErrorAction SilentlyContinue
        $FfprobeCommand = Get-Command ffprobe -ErrorAction SilentlyContinue
    }
    if (-not $FfmpegCommand -or -not $FfprobeCommand) {
        throw "FFmpeg and FFprobe are required. Install with 'winget install -e --id Gyan.FFmpeg', then reopen PowerShell and rerun install.ps1. You may also run: .\install.ps1 -InstallFFmpeg"
    }
    Write-Host "[OK] FFmpeg: $($FfmpegCommand.Source)" -ForegroundColor Green
    Write-Host "[OK] FFprobe: $($FfprobeCommand.Source)" -ForegroundColor Green

    $Base = if ($env:POKUAI_HOME) { $env:POKUAI_HOME } else { Join-Path $env:LOCALAPPDATA 'PokuAI' }
    $Config = if ($env:POKUAI_CONFIG_DIR) { $env:POKUAI_CONFIG_DIR } else { Join-Path $env:APPDATA 'PokuAI' }
    $Venv = Join-Path $Base 'venv'
    $TempRoot = Join-Path $Base 'tmp'
    $PipCache = Join-Path $Base 'cache\pip'

    New-Item -ItemType Directory -Force -Path $Base, $Config, $TempRoot, $PipCache | Out-Null

    Write-Section "POKUAI STORAGE PREFLIGHT"
    Write-Host "Minimum free space:     5 GiB"
    Write-Host "Recommended free space: 8 GiB"
    Write-Host "Temporary workspace:    $TempRoot"
    Write-Host "Pip cache:              $PipCache"

    $InstallFree = Get-AvailableBytes -Path $Base
    $TempFree = Get-AvailableBytes -Path $TempRoot
    $CacheFree = Get-AvailableBytes -Path $PipCache
    Write-Host ""
    Write-Host "Installation drive free: $(Format-GiB $InstallFree)"
    Write-Host "Temporary drive free:    $(Format-GiB $TempFree)"
    Write-Host "Pip cache drive free:    $(Format-GiB $CacheFree)"

    if ($InstallFree -lt $MinimumFreeBytes) {
        throw "Insufficient storage on the PokuAI installation drive. At least 5 GiB free is required; found $(Format-GiB $InstallFree). Set POKUAI_HOME to a drive with more space."
    }
    if ($TempFree -lt $MinimumFreeBytes) {
        throw "Insufficient storage on the temporary drive. At least 5 GiB free is required; found $(Format-GiB $TempFree). Set POKUAI_HOME to a drive with more space."
    }
    if ($CacheFree -lt 1GB) {
        throw "Pip cache drive needs at least 1 GiB free; found $(Format-GiB $CacheFree). Set POKUAI_HOME to a drive with more space."
    }
    if ($InstallFree -lt $RecommendedFreeBytes) {
        Write-Warning "Less than the recommended 8 GiB is available. Installation may still work, but more free space is recommended."
    }
    Write-Host "[OK] Installation, temporary workspace and pip cache storage checks passed." -ForegroundColor Green

    if ($PreflightOnly -or $env:POKUAI_INSTALL_PREFLIGHT_ONLY -eq '1') {
        Write-Host "[OK] Storage preflight completed. No Python packages were installed." -ForegroundColor Green
        return
    }

    # Persist temporary files and pip downloads on the PokuAI drive, not Windows' possibly constrained TEMP path.
    $env:TEMP = $TempRoot
    $env:TMP = $TempRoot
    $env:PIP_CACHE_DIR = $PipCache
    $env:PIP_RETRIES = '20'
    $env:PIP_RESUME_RETRIES = '20'
    $env:PIP_DEFAULT_TIMEOUT = '120'

    $EnvFile = Join-Path $Config '.env'
    $EnvExample = Join-Path $Root '.env.example'
    if (-not (Test-Path $EnvFile) -and (Test-Path $EnvExample)) {
        Copy-Item -LiteralPath $EnvExample -Destination $EnvFile
        Write-Host "[OK] Created user configuration: $EnvFile" -ForegroundColor Green
    }
    elseif (Test-Path $EnvFile) {
        Write-Host "[OK] Existing .env preserved: $EnvFile" -ForegroundColor Green
    }
    else {
        Write-Warning "No .env.example was found. The installer will not generate an empty .env file."
    }

    Write-Section "PYTHON ENVIRONMENT"
    if (-not (Test-Path (Join-Path $Venv 'Scripts\python.exe'))) {
        & $PythonExe @PythonArgs -m venv $Venv
        if ($LASTEXITCODE -ne 0) { throw "Could not create the PokuAI virtual environment at $Venv" }
    }
    else {
        Write-Host "Reusing existing virtual environment: $Venv"
    }

    $VenvPython = Join-Path $Venv 'Scripts\python.exe'
    $PokuaiExe = Join-Path $Venv 'Scripts\pokuai.exe'
    if (-not (Test-Path $VenvPython)) { throw "Virtual environment Python was not created: $VenvPython" }

    Write-Host "Upgrading pip (download cache and retries are enabled)..."
    & $VenvPython -m pip install --upgrade pip --disable-pip-version-check --retries 20 --timeout 120 --resume-retries 20
    if ($LASTEXITCODE -ne 0) { throw "pip upgrade failed. Rerun this installer; completed package downloads are kept in $PipCache." }

    Write-Host "Installing PokuAI from: $Root"
    & $VenvPython -m pip install --disable-pip-version-check --retries 20 --timeout 120 --resume-retries 20 $Root
    if ($LASTEXITCODE -ne 0) { throw "PokuAI dependency installation failed. Rerun this installer to reuse the venv and pip cache at $PipCache." }

    Write-Section "VERIFY INSTALLATION"
    & $VenvPython -m pip check
    if ($LASTEXITCODE -ne 0) { throw "pip check reported broken dependencies. Review the output above." }

    if (-not (Test-Path $PokuaiExe)) { throw "PokuAI CLI executable was not created: $PokuaiExe" }

    $Bin = Join-Path $Venv 'Scripts'
    $UserPath = [Environment]::GetEnvironmentVariable('Path', 'User')
    if ([string]::IsNullOrWhiteSpace($UserPath)) { $UserPath = $Bin }
    elseif (($UserPath -split ';') -notcontains $Bin) { $UserPath = $UserPath.TrimEnd(';') + ';' + $Bin }
    [Environment]::SetEnvironmentVariable('Path', $UserPath, 'User')
    if (($env:Path -split ';') -notcontains $Bin) { $env:Path = $Bin + ';' + $env:Path }

    & $PokuaiExe --version
    if ($LASTEXITCODE -ne 0) { throw "PokuAI version check failed." }
    & $PokuaiExe doctor
    if ($LASTEXITCODE -ne 0) { throw "PokuAI doctor reported a failure. Review the diagnostics above." }

    Write-Section "INSTALLATION COMPLETE"
    Write-Host "PokuAI has been installed successfully." -ForegroundColor Green
    Write-Host "CLI:    $PokuaiExe"
    Write-Host "Config: $EnvFile"
    Write-Host "Cache:  $PipCache"
    Write-Host "Temp:   $TempRoot"
    Write-Host "Open a new PowerShell window, then run: pokuai doctor"
    Write-Host "Example: pokuai smartcut C:\Videos\source.mp4"
}
catch {
    Write-Host ""
    Write-Host "POKUAI INSTALLATION FAILED" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host ""
    Write-Host "Recovery: rerun this installer. The virtual environment and completed pip cache are retained."
    Write-Host "For storage issues, free space on the drive shown above or set POKUAI_HOME to another local drive."
    throw "PokuAI installation failed: $($_.Exception.Message)"
}
