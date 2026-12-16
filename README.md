<div align="center">

# PokuAI · AI Video Engine

**Local-first AI video clipping, face-aware reframing, and captioning for Windows and Linux.**

Developed by **John Elius Ndunguru** · From **ProgrammingTz**

[Website](https://pokujopo.github.io/pokuai/) · [Installation](docs/INSTALLATION.md) · [User Guide](docs/USER_GUIDE.md) · [Configuration](docs/CONFIGURATION.md)

[![CI](https://github.com/pokujopo/pokuai/actions/workflows/ci.yml/badge.svg)](https://github.com/pokujopo/pokuai/actions/workflows/ci.yml)

</div>

PokuAI turns a local video file into short clips with captions. Processing runs on the user's computer by default: source videos and generated clips use local filesystem storage. Faster-Whisper model files are downloaded on first use. Gemini-assisted metadata and Backblaze B2 storage are optional integrations.

> **Development status:** Linux and Windows native installation and CLI checks have been performed. The current development source includes the restored SmartCut framing flags, and Face Tracking has been exercised successfully on a local test video in the Linux/WSL development environment. A successful local test is not a guarantee that every camera angle, codec, resolution, or video will track identically. macOS native testing remains deferred. Do not treat an untagged development checkout as a published release.

## Features

- Local video-file input and local output by default.
- Speech transcription with Faster-Whisper.
- Speech-highlight selection with a local fallback when `GEMINI_API_KEY` is not configured.
- Clip rendering and captions through FFmpeg.
- MediaPipe face detection and face-following Smart Fullscreen Crop.
- Selectable framing styles: face-tracked fullscreen crop, blurred background, clean canvas, split screen, and podcast cinematic.
- Output aspect ratios: `9:16`, `1:1`, `4:5`, and `16:9`.
- Optional Gemini-generated clip metadata.
- Optional Backblaze B2 storage adapter.
- CLI diagnostics, branding, and release-update checks.

## Quick start

### Linux (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y python3-venv ffmpeg git
# From the PokuAI repository directory:
chmod +x install.sh
./install.sh
pokuai doctor
```

### Windows (PowerShell)

Install 64-bit Python 3.11–3.14 and Git. FFmpeg and FFprobe must be available on `PATH` (the installer can optionally use `winget` where supported).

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

PokuAI prints the job ID, manifest path, and output directory when processing completes. The selected Whisper model is downloaded on first use and reused from the local model cache afterwards.

## Video framing and Face Tracking

The basic command uses the engine's default framing behavior and does not ask interactive questions:

```bash
pokuai smartcut video.mp4
```

Add one framing option when you want to override the default:

```bash
# Face Tracking: follow the detected face and fill the selected frame by cropping.
# No blurred background is added by this mode.
pokuai smartcut video.mp4 --facetrace --aspect-ratio 9:16

# Original blurred-background layout (--brur is also accepted as an alias).
pokuai smartcut video.mp4 --blur --aspect-ratio 9:16

# Other available framing styles.
pokuai smartcut video.mp4 --clean-canvas --aspect-ratio 9:16
pokuai smartcut video.mp4 --split-screen --aspect-ratio 9:16
pokuai smartcut video.mp4 --podcast-cinematic --aspect-ratio 16:9
```

Available aspect ratios are `9:16` (vertical), `1:1` (square), `4:5` (portrait), and `16:9` (landscape). The framing switches are mutually exclusive: select one named style per command. The same styles can be selected explicitly with `--framing-style`; see the [User Guide](docs/USER_GUIDE.md) for all values and crop controls.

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

The installers enforce a **5 GiB minimum free-space threshold** on the installation and temporary-storage filesystem and recommend **8 GiB or more**. Pip cache and temporary files are placed in persistent PokuAI directories to avoid small RAM-backed `/tmp` filesystems. Actual space and processing time depend on the operating system, Python wheels, Whisper model, source video, and output settings. Face analysis and rendering add processing work, especially for long clips and high-resolution sources.

## Optional integrations

- **Gemini:** set `GEMINI_API_KEY` to enable Gemini-assisted highlight selection/metadata where supported. Without it, the local transcript-based fallback is used.
- **Backblaze B2:** install the optional B2 dependencies and configure the B2 variables. Local storage remains the default.
- **SVG design rendering:** install the optional `design` extra only when the SVG overlay rendering feature is required.

See [Configuration](docs/CONFIGURATION.md) for details. Never commit `.env` files, API keys, tokens, private source videos, or generated media.

## Updates

The CLI supports `pokuai update-check` and `pokuai update`. Update notices are non-blocking and successful checks are cached. The updater validates HTTPS, release metadata, the permitted wheel host, and the wheel SHA-256 before installing. The default manifest is `https://pokujopo.github.io/pokuai/releases/latest.json`.

**Update delivery uses GitHub Pages and GitHub Releases; no VPS is required.** GitHub Pages hosts the website and `releases/latest.json`. The manifest points to the matching wheel asset attached to the official `pokujopo/pokuai` GitHub Release. See [Release process](docs/RELEASE_PROCESS.md).

## Development status and platforms

| Platform | Current status |
|---|---|
| Linux x86-64 | Native installation and CLI checks passed; Face Tracking exercised on a local test video in the current development source |
| Windows x86-64 | Native installation, doctor, CLI help, and a previous SmartCut end-to-end sample passed; re-test the new framing flags on Windows before the next release |
| macOS Apple Silicon | Native testing deferred; not currently claimed as validated |
| macOS Intel | Not currently a validated release target; MediaPipe support may be limited |

The package metadata declares Python `>=3.11,<3.15`. Confirm the current platform and Python version against the installation guide before reporting compatibility.

## License

PokuAI's original source code and documentation are licensed under the MIT License. See [LICENSE](LICENSE). Third-party assets retain their respective licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
