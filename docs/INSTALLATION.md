# PokuAI installation guide

PokuAI has two supported installation paths: the **Desktop Workbench** for a ready-to-run graphical application, and the **CLI** for terminal-based use and development. They use the same SmartCut engine concepts but have different packaging and setup requirements.

## 1. Choose an installation

| Choose | Best for | What is installed |
|---|---|---|
| Desktop Workbench | Users who want a graphical application | Electron desktop app plus a bundled Python/ML engine, FFmpeg/FFprobe, yt-dlp, Deno, and Faster-Whisper Small model |
| CLI | Terminal users, automation, and developers | Python package in a dedicated environment; selected Whisper model is downloaded on first use |

The Workbench's Python engine and CLI package have independent version numbers. Read the matching release notes and package metadata rather than assuming both version numbers match.

## 2. Desktop Workbench 0.1.4 — Windows x64

1. Open the [PokuAI GitHub Releases page](https://github.com/pokujopo/pokuai/releases).
2. Locate the published **PokuAI Workbench 0.1.4** release and download `PokuAI-0.1.4-x64.exe`.
3. Run the installer and follow the prompts. The installer allows a custom installation directory and can create Start Menu and desktop shortcuts.
4. Launch PokuAI from the shortcut or Start Menu.
5. Open the app's settings to configure an optional Gemini API key. A key is not required for the local transcript-based path.

The packaged Workbench includes its Python engine and media dependencies. Do not install a separate Python runtime or FFmpeg just for this installer.

## 3. Desktop Workbench 0.1.4 — Linux x64

Two package formats are provided when the Workbench release is published.

### Debian/Ubuntu (`.deb`)

```bash
sudo apt install ./PokuAI-0.1.4-amd64.deb
```

The package manager installs declared system-library dependencies. Launch PokuAI from the application menu. To remove the package later:

```bash
sudo apt remove pokuai-workbench
```

### AppImage

```bash
chmod +x PokuAI-0.1.4-x86_64.AppImage
./PokuAI-0.1.4-x86_64.AppImage
```

Use a supported native Linux desktop session. WSL GUI support depends on the host's WSLg and graphics configuration and is not a substitute for testing on a normal Linux desktop.

The Workbench bundles the Python engine, media binaries, and Faster-Whisper Small model. A separate Python, Node.js, FFmpeg, or Deno installation is not required for the packaged application. The host Linux system still needs the shared libraries required by Electron; the `.deb` declares its runtime dependencies.

## 4. Workbench first run

1. Launch PokuAI Workbench.
2. Choose a local video file or enter a supported YouTube URL.
3. Choose the maximum number of clips and target clip duration.
4. Select an output aspect ratio and framing style.
5. Choose a caption template, then enable/disable captions and the watermark as needed.
6. Start SmartCut and wait for the job to finish.
7. Open the generated output folder and inspect the clips.

For control descriptions, supported input notes, and troubleshooting, see [Desktop Workbench Guide](DESKTOP_WORKBENCH.md).

## 5. CLI system requirements

- 64-bit Windows or Linux.
- Python 3.11, 3.12, 3.13, or 3.14 (`pyproject.toml` requires `>=3.11,<3.15`).
- FFmpeg and FFprobe available on `PATH`.
- At least **5 GiB free** on the installation and temporary-storage filesystem; **8 GiB or more is recommended**.
- Internet access during installation and the first Whisper model download.

The CLI installer places pip cache and temporary files in persistent PokuAI directories rather than relying on a potentially small RAM-backed `/tmp` filesystem.

## 6. CLI — Linux (Ubuntu/Debian)

Install prerequisites:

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

Storage-only preflight:

```bash
POKUAI_INSTALL_PREFLIGHT_ONLY=1 ./install.sh
```

## 7. CLI — Windows PowerShell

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

The installer creates the environment under `%LOCALAPPDATA%\PokuAI\venv`, stores pip cache and temporary files under `%LOCALAPPDATA%\PokuAI`, creates per-user configuration under `%APPDATA%\PokuAI\.env` when `.env.example` is present, and adds the environment's `Scripts` directory to the user's PATH. Open a new PowerShell window after installation.

Verify:

```powershell
pokuai --version
pokuai doctor
```

The `-Scope Process` execution-policy command only changes policy for the current PowerShell process.

## 8. CLI configuration and first model download

The installer copies `.env.example` to the per-user configuration path only if the destination file does not already exist. Existing user configuration is preserved.

| Platform | Default configuration file |
|---|---|
| Linux | `~/.config/pokuai/.env` or `$XDG_CONFIG_HOME/pokuai/.env` |
| Windows | `%APPDATA%\PokuAI\.env` |
| macOS | `~/Library/Application Support/PokuAI/.env` (native testing deferred) |

Set `POKUAI_CONFIG_DIR` to override the configuration directory. Process environment variables take precedence over `.env` values.

Run diagnostics and a first local job:

```bash
pokuai doctor
pokuai smartcut /path/to/source.mp4 --whisper-model base --whisper-device cpu
```

The CLI downloads the selected Faster-Whisper model on first use and reuses the local cache afterwards. Choose a model appropriate for available memory, speed, and transcription quality. This is different from Workbench 0.1.4, which bundles the Small model.

## 9. Optional CLI components

### SVG design rendering

Core installation does not install the optional CairoSVG dependency. Install it inside the PokuAI environment only when SVG overlay rendering is needed:

```bash
~/.local/share/pokuai/venv/bin/python -m pip install '.[design]'
```

Windows:

```powershell
& "$env:LOCALAPPDATA\PokuAI\venv\Scripts\python.exe" -m pip install ".[design]"
```

The `[OPTIONAL] SVG design rendering is not installed` doctor message is not a core-installation failure.

### Backblaze B2

Local storage is the default. For B2, install the optional dependencies in the PokuAI environment and configure the B2 variables documented in [Configuration](CONFIGURATION.md). Do not enable B2 until endpoint, credentials, and bucket names are valid.

## 10. Upgrade and uninstall

Workbench installers are distributed as versioned assets on the [GitHub Releases page](https://github.com/pokujopo/pokuai/releases). Download and install the newer Workbench installer for your platform. The CLI's `pokuai update-check` and `pokuai update` commands update the CLI package; they are not the Workbench desktop-app updater.

Removing the CLI environment does not automatically delete user configuration, outputs, workspaces, or downloaded model caches. Back up user data before manual removal. Removing the Debian Workbench package does not imply deletion of user-created output files.
