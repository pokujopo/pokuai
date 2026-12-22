<!-- POKUAI_V025_RELEASE_DOCS -->
# PokuAI Features — v0.2.5

PokuAI is a local-first AI video clipping engine for Windows and Linux desktop workflows and the Python CLI.

## Sources
- Supported HTTPS YouTube URLs (downloaded with yt-dlp; internet required).
- Local video files accessible to the PokuAI process.

## SmartCut controls
- Duration: 15–600 seconds per clip.
- Maximum output: 1–50 clips per job.
- Aspect ratios: 9:16, 1:1, 4:5 and 16:9.
- Framing: auto, FaceTrace/`smart_fullscreen_crop`, original blur background, clean canvas, split screen and podcast cinematic.
- Captions: on/off with classic, bold-highlight, clean or boxed templates.
- Watermark: on/off.

## Processing and storage
PokuAI uses Faster-Whisper for speech transcription, FFmpeg for rendering and MediaPipe-based face detection/tracking where supported. It works without a Gemini key using a local transcript-based fallback. Gemini-assisted selection and metadata are optional and may transmit relevant transcript/metadata content to Google's Gemini service.

Local storage is the default. Optional Backblaze B2 integration is available for configured CLI workflows. MCP preview currently supports local MP4 storage.

## MCP
Six MCP tools expose capability discovery, clip creation, job status, clip listing, preview and cancellation. Both STDIO and Streamable HTTP transports are supported. See [MCP setup and prompts](https://pokuai.online/mcp/).
