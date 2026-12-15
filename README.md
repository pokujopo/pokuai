<div align="center">

# PokuAI · AI Video Engine

**Local-first AI video clipping and captioning for Windows and Linux.**

Developed by **John Elius Ndunguru** · From **ProgrammingTz**

[Website](https://pokujopo.github.io/pokuai) · [Installation](docs/INSTALLATION.md) · [User Guide](docs/USER_GUIDE.md) · [Configuration](docs/CONFIGURATION.md)

[![CI](https://github.com/pokujopo/pokuai/actions/workflows/ci.yml/badge.svg)](https://github.com/pokujopo/pokuai/actions/workflows/ci.yml)

</div>

PokuAI turns a local video file into short clips with captions. Processing runs on the user's computer by default: video files and generated clips use local filesystem storage. Whisper model files are downloaded on first use. Gemini metadata generation and Backblaze B2 storage are optional integrations.

> **Project status:** Linux and Windows native installation, CLI diagnostics, and a Windows SmartCut end-to-end sample have been tested for version `0.2.3`. macOS native testing is deferred. These results are test evidence for the current development baseline, not a guarantee that every device, codec, or video will behave identically.

## Features

- Local video-file input and local output by default.
- Speech transcription with Faster-Whisper.
- Speech-highlight selection with a local fallback when `GEMINI_API_KEY` is not configured.
- Clip rendering and captions through FFmpeg.
- Face-tracking support through MediaPipe.
- Optional Gemini-generated clip metadata.
- Optional Backblaze B2 storage adapter.
- CLI diagnostics, branding, and release-update checks.

## Quick start

### Linux (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y python3-venv ffmpeg
# From the PokuAI repository directory:
chmod +x install.sh
./install.sh
pokuai doctor
```

### Windows (PowerShell)

Install 64-bit Python 3.11–3.14 and Git. FFmpeg must be available on `PATH` (the installer can optionally use `winget` where supported).

```powershell
# From the PokuAI repository directory:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\install.ps1
pokuai doctor
```

See the full [installation guide](docs/INSTALLATION.md), including storage requirements and troubleshooting.

## First SmartCut job

Linux:

```bash
pokuai smartcut "$HOME/Videos/source.mp4" \
  --whisper-model base \
  --whisper-device cpu \
  --max-clips 2 \
  --caption-template clean \
  --output-dir "$HOME/Videos/PokuAI-output"
```

Windows PowerShell:

```powershell
pokuai smartcut "$env:USERPROFILE\Videos\source.mp4" `
  --whisper-model base `
  --whisper-device cpu `
  --max-clips 2 `
  --caption-template clean `
  --output-dir "$env:USERPROFILE\Videos\PokuAI-output"
```

PokuAI prints the job ID, manifest path, and output directory when processing completes. The selected Whisper model is downloaded from Hugging Face on the first run and reused from the local model cache afterwards.

## Documentation

- [Installation guide](docs/INSTALLATION.md)
- [Complete user guide](docs/USER_GUIDE.md)
- [Configuration reference](docs/CONFIGURATION.md)
- [GitHub and release process](docs/RELEASE_PROCESS.md)
- [Architecture diagram](docs/assets/architecture.svg)
- [Installation flow diagram](docs/assets/installation-flow.svg)
- [SmartCut pipeline diagram](docs/assets/smartcut-pipeline.svg)
- [Configuration locations diagram](docs/assets/config-locations.svg)

## Resource and storage requirements

The installers enforce a **5 GiB minimum free-space threshold** on the installation and temporary-storage filesystem and recommend **8 GiB or more**. Pip cache and temporary files are placed in persistent PokuAI directories to avoid small RAM-backed `/tmp` filesystems. Actual space and processing time depend on the operating system, Python wheels, Whisper model, source video, and output settings.

## Optional integrations

- **Gemini:** set `GEMINI_API_KEY` to enable Gemini-assisted highlight metadata. Without it, local transcript-based fallback is used.
- **Backblaze B2:** install the optional B2 dependencies and configure the B2 variables. Local storage remains the default.
- **SVG design rendering:** install the optional `design` extra only when the SVG overlay rendering feature is required.

See [Configuration](docs/CONFIGURATION.md) for details. Never commit `.env` files, API keys, tokens, or private source videos.

## Updates

The CLI supports `pokuai update-check` and `pokuai update`. Update notices are non-blocking and successful checks are cached. The updater validates HTTPS, the release manifest, the wheel host, and the wheel SHA-256 before installing. The default manifest is `https://pokujopo.github.io/pokuai/releases/latest.json`.

**Update delivery uses GitHub Pages and GitHub Releases.** The manifest is hosted at `https://pokujopo.github.io/pokuai/releases/latest.json` and points to the matching wheel attached to the official GitHub Release. PokuAI verifies the release URL and SHA-256 before installation. See [Release process](docs/RELEASE_PROCESS.md).

## Development status and platforms

| Platform | Current status |
|---|---|
| Linux x86-64 | Native install and CLI checks passed; local SmartCut tests performed |
| Windows x86-64 | Native install, doctor, CLI help, and one SmartCut end-to-end sample passed |
| macOS Apple Silicon | Testing deferred; not currently claimed as validated |
| macOS Intel | Core compatibility is not currently part of the validated release target; MediaPipe support may be limited |

The package metadata declares Python `>=3.11,<3.15`. Confirm the current platform and Python version against the installation guide before reporting compatibility.

## License and use

The package metadata currently declares `LicenseRef-Proprietary`. Public repository visibility does not grant permission to redistribute, relicense, or commercially repackage the source. Obtain written permission from the copyright holder for uses not expressly authorized.

## License


PokuAI's original source code and documentation are licensed under the
MIT License. See [LICENSE](LICENSE).

Third-party assets retain their respective licenses. See
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for details.
