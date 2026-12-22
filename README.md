<div align="center">

# PokuAI · AI Video Engine

**Local-first AI video clipping, face-aware reframing, captions, and MCP server integration for Windows and Linux.**

Developed by **John Elius Ndunguru** · From **ProgrammingTz**

[Website](https://pokuai.online/) · [Installation](docs/INSTALLATION.md) · [Desktop Workbench Guide](docs/DESKTOP_WORKBENCH.md) · [CLI User Guide](docs/USER_GUIDE.md) · [MCP Integration](docs/MCP_CLI.md)

[![CI](https://github.com/pokujopo/pokuai/actions/workflows/ci.yml/badge.svg)](https://github.com/pokujopo/pokuai/actions/workflows/ci.yml)

</div>

PokuAI provides two ways to run its SmartCut video engine:

- **PokuAI Workbench Desktop** — a Windows and Linux desktop application with a bundled engine and media runtime. The 0.1.5 installers omit the large Faster-Whisper Small model; it downloads automatically when the first transcription job needs it and is cached for reuse.
- **PokuAI CLI** — a standalone command-line installation for users and developers who prefer terminal-based processing and configuration.

Both are local-first. Local source files and rendered clips are processed and stored on the user's computer by default. Optional YouTube URL input uses the bundled download tools and requires internet access. Gemini assistance is optional; when enabled, relevant transcript or metadata content may be sent to Google's Gemini service. Do not enable it for confidential media unless that use is permitted.

> **Version note:** the Desktop Workbench version (`desktop/package.json`) and Python CLI/package version (`pyproject.toml`) are independent. Workbench 0.1.4 does not mean the CLI package has the same version. Check each package's own version output and the corresponding release notes.
>
> **Release status:** Windows and Linux Workbench 0.1.4 installers have been built and tested locally. A successful local test does not guarantee identical behavior for every device, video, codec, or Linux distribution. Do not treat a local build or an untagged source checkout as a published GitHub release.

## Workbench features

- Import a local video file or provide a supported YouTube URL.
- Generate a user-selected maximum number of clips, with chronological output ordering.
- Choose clip duration and output aspect ratio.
- Select framing styles including Face Tracking, blurred background, clean canvas, split screen, and podcast cinematic.
- Choose a caption style or disable captions.
- Enable or disable the PokuAI watermark.
- Use local transcript-based processing without a Gemini key; Gemini assistance is optional.
- Open the PokuAI website from the application using the system browser.

See the [Desktop Workbench Guide](docs/DESKTOP_WORKBENCH.md) for installation and operation details.

## CLI features

- Local video-file input and local output by default.
- Speech transcription with Faster-Whisper.
- Speech-highlight selection with a local fallback when `GEMINI_API_KEY` is not configured.
- FFmpeg clip rendering and captions.
- MediaPipe face detection and face-following Smart Fullscreen Crop.
- Framing styles: `smart_fullscreen_crop`, `original_blur_background`, `clean_canvas`, `split_screen`, and `podcast_cinematic`.
- Output aspect ratios: `9:16`, `1:1`, `4:5`, and `16:9`.
- Optional Gemini-generated clip metadata, Backblaze B2 storage, and SVG design rendering.
- CLI diagnostics and release-update checks.
- MCP server with six tools over STDIO and Streamable HTTP for compatible AI clients.

<!-- POKUAI_LEGACY_UPDATE_COMPAT_V1 -->
## Existing CLI users: updater compatibility

CLI **0.2.3** already points to `pokuai.online`; after the official **0.2.6** Pages deployment publishes the wheel on that same origin, run `pokuai update-check` and `pokuai update` to move forward without reinstalling. CLI **0.2.5** uses the previous `pokujopo.github.io` manifest origin, so it needs a one-time installer transition to **0.2.6**. The installer reuses the existing virtual environment and preserves your user `.env`, job history and rendered media. Do not uninstall PokuAI or delete user-data folders. See the [Legacy CLI upgrade guide](docs/LEGACY_UPGRADE.md) for the exact steps and a fallback installer path.

## Quick start — Desktop Workbench

Download the matching installer from the [PokuAI GitHub Releases page](https://github.com/pokujopo/pokuai/releases) when the Workbench release is published:

| Platform | Installer |
|---|---|
| Windows x64 | `PokuAI-0.1.5-x64.exe` |
| Linux x64 | `PokuAI-0.1.5-x86_64.AppImage` or `PokuAI-0.1.5-amd64.deb` |

Linux AppImage:

```bash
chmod +x PokuAI-0.1.5-x86_64.AppImage
./PokuAI-0.1.5-x86_64.AppImage
```

Linux Debian/Ubuntu package:

```bash
sudo apt install ./PokuAI-0.1.5-amd64.deb
```

Windows: run `PokuAI-0.1.5-x64.exe` and follow the installer. The installer can create Start Menu and desktop shortcuts.

See [Installation](docs/INSTALLATION.md) and the [Desktop Workbench Guide](docs/DESKTOP_WORKBENCH.md). The release page is authoritative for which assets have actually been published.

## Quick start — CLI

### Linux (Ubuntu/Debian)

```bash
sudo apt update
sudo apt install -y python3-venv ffmpeg git
chmod +x install.sh
./install.sh
pokuai doctor
```

### Windows (PowerShell)

Install 64-bit Python 3.11–3.14 and Git. Ensure FFmpeg and FFprobe are available on `PATH` (the installer can optionally use `winget` where supported).

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\install.ps1
pokuai doctor
```

See the [CLI installation guide](docs/INSTALLATION.md) and [CLI user guide](docs/USER_GUIDE.md).

## CLI example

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

The CLI's first use downloads its selected Faster-Whisper model and reuses the local model cache afterwards. This differs from the Workbench 0.1.4 package, which bundles the Small model.

## MCP integration

PokuAI CLI exposes six MCP tools for capability discovery, clip creation, job status, clip listing, preview and cancellation. Both STDIO and Streamable HTTP transports are supported. Video processing stays on the machine running the PokuAI server by default.

- [MCP setup, client configuration and troubleshooting](docs/MCP_CLI.md)
- [MCP video preview and security](docs/MCP_VIDEO_PREVIEW.md)
- [Ready-to-copy MCP prompts](docs/MCP_PROMPTS.md)
- [PokuAI feature reference](docs/FEATURES.md)
- [Website MCP guide](https://pokuai.online/mcp/)

Start a direct local connection with `pokuai mcp serve --transport stdio`, or start a shared local endpoint with `pokuai mcp serve --transport streamable-http --host 127.0.0.1 --port 8765`.


## Choose your PokuAI workflow

- **PokuAI CLI 0.2.6** — the local video engine for terminal users, automation and MCP. The Whisper model downloads only when transcription is first needed and is cached locally.
- **PokuAI MCP Manager 0.1.0 (Windows)** — a small GUI to start/stop the local MCP server, copy `http://127.0.0.1:8765/mcp`, and copy a Claude STDIO config. It requires the CLI engine, but not Desktop Workbench. Download it from the [MCP Manager release](https://github.com/pokujopo/pokuai/releases/tag/mcp-manager-v0.1.0).
- **PokuAI Workbench 0.1.5** — the full desktop video-editing GUI for creators who want to select videos and configure SmartCut visually. Its installers no longer bundle the large Whisper model; it downloads on first transcription and caches it.

The MCP Manager is not a video editor or a standalone engine. It is a local-only controller for the CLI MCP server. See the [Windows MCP Manager guide](docs/MCP_MANAGER_WINDOWS.md) and [30-second demo recording plan](docs/DEMO_VIDEO_SHOTLIST.md).

## Documentation

- [Installation guide — Desktop and CLI](docs/INSTALLATION.md)
- [Desktop Workbench user guide](docs/DESKTOP_WORKBENCH.md)
- [CLI user guide](docs/USER_GUIDE.md)
- [Configuration reference](docs/CONFIGURATION.md)
- [Release process](docs/RELEASE_PROCESS.md)
- [PokuAI features](docs/FEATURES.md)
- [MCP setup guide](docs/MCP_CLI.md)
- [MCP prompt library](docs/MCP_PROMPTS.md)
- [Changelog](CHANGELOG.md)
- [Architecture diagram](docs/assets/architecture.svg)
- [Installation flow diagram](docs/assets/installation-flow.svg)
- [SmartCut pipeline diagram](docs/assets/smartcut-pipeline.svg)
- [Configuration locations diagram](docs/assets/config-locations.svg)

## Resource and storage requirements

The CLI installers enforce a **5 GiB minimum free-space threshold** on the installation and temporary-storage filesystem and recommend **8 GiB or more**. Workbench installers are much larger because they include a packaged Python/ML engine, FFmpeg/FFprobe, download tools, and the Faster-Whisper Small model. Reserve enough free disk space for the installer, extracted application, and working files; actual requirements depend on the operating system and input/output media.

Workbench processing is local by default. The source and generated clips are written to local storage. YouTube URL input requires internet access to retrieve the source. Gemini is optional and requires a user-provided API key and internet access.

## Optional CLI integrations

- **Gemini:** set `GEMINI_API_KEY` to enable Gemini-assisted highlight selection/metadata where supported. Without it, the local transcript-based fallback is used.
- **Backblaze B2:** install optional B2 dependencies and configure the B2 variables. Local storage remains the default.
- **SVG design rendering:** install the optional `design` extra only when SVG overlay rendering is required.

See [Configuration](docs/CONFIGURATION.md). Never commit `.env` files, API keys, tokens, private source videos, or generated media.

## CLI updates and Workbench releases

The CLI supports `pokuai update-check` and `pokuai update`. Its default manifest is `https://pokuai.online/releases/latest.json`; the manifest and website are delivered through GitHub Pages, while the verified CLI wheel is mirrored to the same `pokuai.online` origin for legacy updater compatibility and retained as a GitHub Release asset.

The Workbench has a separate installer workflow: `.github/workflows/workbench-release.yml`. It builds Windows and Linux installers. A tag matching `workbench-v*` (for example, `workbench-v0.1.4`) triggers the build and GitHub Release publishing job. A manual workflow dispatch builds and uploads Actions artifacts but does not by itself publish a GitHub Release. See [Release process](docs/RELEASE_PROCESS.md).

## License

PokuAI's original source code and documentation are licensed under the MIT License. See [LICENSE](LICENSE). Third-party assets retain their respective licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
