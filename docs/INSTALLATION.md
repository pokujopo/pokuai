# PokuAI installation guide

This guide covers the standalone local installation. PokuAI's default mode does not require a PokuAI-hosted processing account, a remote worker, or a VPS.

## 1. System requirements

- 64-bit Windows or Linux.
- Python 3.11, 3.12, 3.13, or 3.14 (package metadata requires `>=3.11,<3.15`).
- FFmpeg and FFprobe available on `PATH`.
- At least **5 GiB free** on the installation and temporary-storage filesystem; **8 GiB or more is recommended**.
- Internet access during installation and the first Whisper model download.

The installers check free disk space before downloading Python dependencies. They place pip cache and temporary files under persistent PokuAI directories rather than relying on a potentially small RAM-backed temporary filesystem. MediaPipe is part of the supported face-detection/tracking dependency set for the tested Windows and Linux targets.

## 2. Linux: Ubuntu and Debian

Install operating-system prerequisites:

```bash
sudo apt update
sudo apt install -y python3-venv ffmpeg git
```

Clone the repository or enter an existing checkout:

```bash
git clone https://github.com/pokujopo/pokuai.git
cd pokuai
```

Install and verify:

```bash
chmod +x install.sh
./install.sh
pokuai --version
pokuai doctor
```

The installer creates a dedicated environment under `~/.local/share/pokuai` by default and adds `~/.local/bin` to the login profile. Open a new login shell or run:

```bash
source ~/.profile
```

Custom installation directory:

```bash
POKUAI_HOME="$HOME/apps/pokuai" ./install.sh
```

Storage-only check without installing packages:

```bash
POKUAI_INSTALL_PREFLIGHT_ONLY=1 ./install.sh
```

## 3. Windows: PowerShell

### Prerequisites

1. Install 64-bit Python 3.11–3.14 and ensure the Python launcher/command is available.
2. Install Git for Windows if cloning the repository.
3. Ensure FFmpeg and FFprobe are available on `PATH`. The installer has an optional `-InstallFFmpeg` path that attempts to use `winget` where available.
4. Use a local drive with at least 5 GiB free; 8 GiB or more is recommended.

### Clone and install

```powershell
git clone https://github.com/pokujopo/pokuai.git
Set-Location .\pokuai
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\install.ps1
```

If FFmpeg is missing and `winget` is available:

```powershell
.\install.ps1 -InstallFFmpeg
```

Run storage checks only:

```powershell
.\install.ps1 -PreflightOnly
```

The installer creates the environment under `%LOCALAPPDATA%\PokuAI\venv`, stores the pip cache and temporary files under `%LOCALAPPDATA%\PokuAI`, creates the per-user configuration under `%APPDATA%\PokuAI\.env` when `.env.example` is present, and adds the environment's `Scripts` directory to the user's PATH. Open a new PowerShell window after installation.

Verify:

```powershell
pokuai --version
pokuai doctor
```

### PowerShell execution policy

The `-Scope Process` command changes execution policy only for the current PowerShell process; it does not permanently change the machine-wide or user-wide policy.

## 4. Configuration file

The installer copies `.env.example` to the per-user configuration path if the destination file does not already exist. Existing user configuration is preserved.

Default locations:

| Platform | Configuration file |
|---|---|
| Linux | `~/.config/pokuai/.env` (or `$XDG_CONFIG_HOME/pokuai/.env`) |
| Windows | `%APPDATA%\PokuAI\.env` |
| macOS | `~/Library/Application Support/PokuAI/.env` (native testing deferred) |

Set `POKUAI_CONFIG_DIR` to override the configuration directory. Environment variables already present in the process take precedence over values loaded from `.env`.

Do not commit `.env` files or share API keys and storage credentials.

## 5. First run and model download

Run diagnostics:

```bash
pokuai doctor
```

Then process a local video:

```bash
pokuai smartcut /path/to/source.mp4 --whisper-model base --whisper-device cpu
```

The first run downloads the selected Faster-Whisper model. Later runs use the local model cache. Choose a model appropriate for available memory, speed, and desired transcription quality.

For a Face Tracking vertical crop, use:

```bash
pokuai smartcut /path/to/source.mp4 --facetrace --aspect-ratio 9:16
```

For the blurred-background style instead:

```bash
pokuai smartcut /path/to/source.mp4 --blur --aspect-ratio 9:16
```

These are optional per-job overrides; without a framing flag, SmartCut uses its default framing behavior. See the [User Guide](USER_GUIDE.md) for other styles and Windows PowerShell examples.

## 6. Optional components

### SVG design rendering

Core installation does not install the optional CairoSVG rendering dependency. Install it inside the PokuAI environment when the optional SVG overlay renderer is needed:

```bash
# Run from the repository directory containing pyproject.toml.
~/.local/share/pokuai/venv/bin/python -m pip install '.[design]'
```

For Windows, run the equivalent command using:

```powershell
& "$env:LOCALAPPDATA\PokuAI\venv\Scripts\python.exe" -m pip install ".[design]"
```

The `[OPTIONAL] SVG design rendering is not installed` doctor message is not a core-installation failure.

### Backblaze B2

Local storage is the default. For B2, install the optional dependencies in the PokuAI environment and configure the B2 variables documented in [Configuration](CONFIGURATION.md). Do not enable B2 until the endpoint, credentials, and bucket names are valid.

## 7. Upgrade and uninstall

Use the documented updater after the GitHub Pages release manifest and its matching GitHub Release wheel have been published:

```bash
pokuai update-check
pokuai update
```

Uninstalling removes the PokuAI environment and CLI path entry; it does not automatically delete user configuration, outputs, workspaces, or downloaded model caches. Review and back up those user data locations before manual removal.
