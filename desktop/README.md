# PokuAI Workbench — development build

This desktop interface launches the existing Python SmartCut engine.

Requirements:

- Node.js 20 or newer.
- Python 3.11–3.14.
- PokuAI Python dependencies installed.
- FFmpeg and FFprobe available on PATH.
- yt-dlp available for YouTube inputs.
- Deno may be needed by the YouTube extractor.

From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -e .
cd desktop
npm install
npm run dev
```

On Windows, use `.venv\Scripts\python.exe`.

Set `POKUAI_PYTHON` to a full Python executable path if the engine
is installed in a different environment.

This is a development build, not a self-contained public installer.
The Windows/Linux release still needs a tested bundled Python/ML
runtime, FFmpeg/FFprobe and yt-dlp. Android requires its own mobile
client connected to an authenticated processing API.
