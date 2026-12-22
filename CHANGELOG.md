# Changelog

<!-- POKUAI_LEGACY_UPDATE_COMPAT_V1 -->
## PokuAI Workbench 0.1.5
### Improved
- Reduced Windows/Linux installer size by no longer bundling the large Faster-Whisper Small model. The model downloads on first transcription and is cached for subsequent jobs.

## PokuAI MCP Manager 0.1.0 (Windows)
### Added
- Added a lightweight Windows-only GUI to start/stop the local PokuAI MCP server, copy the loopback URL and copy a Claude-compatible STDIO configuration. It requires the PokuAI CLI engine and does not require Desktop Workbench.

## PokuAI CLI 0.2.6
### Improved
- Moved the default update manifest to the canonical `pokuai.online` HTTPS origin.
- Publish the SHA-256-verified wheel on the same origin as the manifest, retaining compatibility with legacy same-host updater clients.
- Tightened same-origin URL validation while retaining the exact official PokuAI GitHub Release allowlist for explicitly configured feeds.
- Added a one-time legacy upgrade guide and explicit reuse of existing Linux CLI virtual environments.

## PokuAI CLI 0.2.5

### Added

- Added the local-first MCP server with STDIO and Streamable HTTP transports.
- Added six MCP tools for capabilities, clip creation, job status, clip listing, video preview and job cancellation.
- Added an MCP Apps HTML5 video player with portrait-safe sizing, app fullscreen requests and browser fullscreen fallback.
- Added short-lived, manifest-verified preview tickets and byte-range MP4 streaming for local clips.
- Added public feature documentation, MCP client setup instructions and ready-to-use prompt examples.

### Improved

- Aligned package, source-checkout and updater version reporting for the CLI release.
- Strengthened update-manifest validation so the wheel filename must match the manifest version.
- Updated CI and release workflows to run the complete pytest suite and dependency/syntax checks before publishing a wheel.


Notable changes to PokuAI are recorded here. Desktop Workbench and Python CLI versions are tracked separately.

## PokuAI Workbench 0.1.4

### Added and improved

- Added the optional Gemini API key setting in the Desktop Workbench. The Electron main process stores the key using `safeStorage`; the raw key is not returned to the renderer as a normal settings value.
- Added/updated the PokuAI website control to open the official website in the system's external browser.
- Updated application branding and installer icons for Windows and Linux.
- Added configurable clip settings to the desktop SmartCut job flow: maximum clips, target clip duration, aspect ratio, framing style, caption template, captions on/off, and watermark on/off.
- Packaged the desktop engine with the media runtime and Faster-Whisper Small model for standalone Windows and Linux installers.

### SmartCut fixes

- Fixed the fallback clip-selection path so it respects the selected maximum clip count instead of using a hardcoded cap.
- Changed final clip ordering to chronological start-time order.
- Added a segment-to-word timing fallback for caption generation when Whisper returns segment text but no word-level timestamps, preventing empty captions in that case.
- Preserved the Windows ASS subtitle filter-path escaping fix for local video rendering.

### Release assets

The Workbench workflow targets these platform assets:

- Windows x64: `PokuAI-0.1.4-x64.exe`
- Linux x64: `PokuAI-0.1.4-x86_64.AppImage`
- Debian/Ubuntu x64: `PokuAI-0.1.4-amd64.deb`

A file listed here is not necessarily published yet. Check the [GitHub Releases page](https://github.com/pokujopo/pokuai/releases) for the actual published assets.

### Validation record

The 0.1.4 Windows and Linux installers were built and locally tested. Windows regression coverage included local video processing, YouTube clip count/order, duration/aspect/framing controls, captions, watermark, optional Gemini key persistence, website external-open behavior, and branding. Linux validation included the bundled engine doctor, AppImage launch/runtime checks, and DEB installation/runtime checks. Results apply to the tested machines and sample media; they are not a guarantee for every system or source video.

## Python CLI

The Python CLI package uses the independent version declared in `pyproject.toml`. Add CLI release entries here when that package is versioned and published; do not infer its version from the Workbench version.
