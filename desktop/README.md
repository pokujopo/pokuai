# PokuAI Workbench Desktop — developer guide

PokuAI Workbench is an Electron desktop interface for the bundled Python SmartCut engine. The public installer build is self-contained: it includes a PyInstaller engine, FFmpeg/FFprobe, yt-dlp, Deno, required Python modules, and the Faster-Whisper Small model. End users do not need a separate Python or Node.js installation for the packaged app.

For end-user installation and operation, see [docs/DESKTOP_WORKBENCH.md](../docs/DESKTOP_WORKBENCH.md). This file is for developers building the desktop app from source.

## Development requirements

- Windows x64 or Linux x64 development environment.
- Node.js and npm compatible with the Electron project; the Workbench CI workflow currently uses Node.js 24.
- Python 3.11–3.14 supported by the engine package metadata.
- FFmpeg and FFprobe available to `scripts/build_engine.py`.
- Deno available for the YouTube download/extraction path.
- Network access for package installation and for downloading the model if it is not already cached.
- Enough free disk space for Python wheels, the bundled engine/model, Electron runtime, and installer staging files. A Workbench build is large.

## Build the bundled engine

Run from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
python -m pip install 'pyinstaller>=6.22,<7'
python scripts/build_engine.py
```

On Windows PowerShell, activate `.venv\Scripts\Activate.ps1` and run the same Python commands with `python`.

The engine output is written to `engine-dist/pokuai-engine/`. The desktop packager copies this directory into the application resources. Do not delete it before packaging.

## Install desktop dependencies and run in development

```bash
npm ci --prefix desktop
npm run dev --prefix desktop
```

Build commands:

```bash
# Linux x64: AppImage and Debian package
npm run dist:linux --prefix desktop

# Windows x64: NSIS installer (run on Windows)
npm run dist:win --prefix desktop
```

Outputs are written to `desktop/dist/`. The Linux and Windows installers must be built on their corresponding operating systems; use the GitHub Actions Workbench workflow for the official matrix build.

## Local validation

From the repository root:

```bash
git diff --check
python -m pytest -q
python -m compileall -q smartcut
```

Also run the packaged engine's `doctor` command and launch the packaged desktop app on the target OS. A successful developer-mode run alone does not validate a packaged installer.

## Release workflow

The official workflow is `.github/workflows/workbench-release.yml`. It builds Linux AppImage/DEB and Windows NSIS installers. A `workbench-v*` tag triggers GitHub Release publishing; manual dispatch builds artifacts but does not publish a Release by itself. Follow [docs/RELEASE_PROCESS.md](../docs/RELEASE_PROCESS.md).
