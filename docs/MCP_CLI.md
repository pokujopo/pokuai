<!-- POKUAI_V025_RELEASE_DOCS -->
# PokuAI MCP Server — v0.2.5

PokuAI exposes the local SmartCut engine through the Model Context Protocol (MCP). It provides six tools for capability discovery, job creation, job monitoring, clip listing, preview and cancellation. Video processing remains on the computer running PokuAI by default.

## Requirements

- PokuAI CLI installed from the official release or source checkout.
- FFmpeg and FFprobe installed and available on `PATH`.
- yt-dlp available on `PATH` (or `YTDLP_BINARY` set) for YouTube input.
- Deno available for supported YouTube JavaScript challenges and full-format extraction.
- For local files, the path must be readable by the PokuAI server process.
- Gemini API access is optional; local transcript-based fallback is used where supported when no key is configured.

Run `pokuai doctor` before configuring an assistant.

## Transports

> **Windows, macOS and Linux:** Copy each command below as a single line. Do not add Bash's `\` line-continuation character in PowerShell or Command Prompt. If you prefer multiple lines, PowerShell uses a backtick (`` ` ``) and Command Prompt uses `^`; the continuation character must be the final character on the line.

### STDIO — direct local process

```bash
pokuai mcp serve --transport stdio
```

STDIO is a good default for one local MCP client. The client starts the process and communicates over standard input/output. Do not print banners, debug logs or other non-protocol text to stdout.

Generate a client configuration for the current installation:

```bash
pokuai mcp config
```

The generated configuration is a starting point; use the full executable path if your desktop client cannot resolve `pokuai` from PATH.

### Streamable HTTP — shared local endpoint

Start the server in a dedicated terminal:

```bash
pokuai mcp serve --transport streamable-http --host 127.0.0.1 --port 8765
```

MCP endpoint:

```text
http://127.0.0.1:8765/mcp
```

Keep the process running while clients are connected. The default binding is loopback-only. ChatGPT Desktop can connect using its Streamable HTTP custom MCP configuration on the same computer. Claude Desktop can use a local bridge such as `mcp-remote`; see the website MCP guide for the tested bridge example.

STDIO and Streamable HTTP use the same tools and job engine. They are different transports, not different SmartCut implementations.

## Available tools

1. `pokuai_get_capabilities` — supported sources, duration limits, clip counts, aspect ratios, framing styles and caption templates.
2. `pokuai_create_clips` — start a SmartCut job from a local file or supported HTTPS YouTube URL.
3. `pokuai_get_job_status` — read progress, stage, status and errors.
4. `pokuai_list_clips` — list completed MP4 clips, output paths and metadata.
5. `pokuai_preview_clip` — issue a short-lived preview URL for a verified completed clip; MCP Apps-capable hosts can render an inline player.
6. `pokuai_cancel_job` — request cancellation at the next safe processing checkpoint.

## Processing limits and options

- Clip duration: 15–600 seconds.
- Maximum clips per job: 1–50.
- Aspect ratios: `9:16`, `1:1`, `4:5`, `16:9`.
- Framing styles: `auto`, `smart_fullscreen_crop`, `original_blur_background`, `clean_canvas`, `split_screen`, `podcast_cinematic`.
- Caption templates: `classic`, `bold_highlight`, `clean`, `boxed`.
- Captions and watermark can be enabled or disabled.

`smart_fullscreen_crop` is the FaceTrace/face-aware reframing option. Actual tracking quality depends on face visibility, camera movement and source resolution.

## Job workflow

1. Call `pokuai_get_capabilities` to inspect supported options.
2. Call `pokuai_create_clips` once and save its returned `job_id`.
3. Poll `pokuai_get_job_status` until the job is `completed` or `failed`.
4. When completed, call `pokuai_list_clips`.
5. For a finished clip, call `pokuai_preview_clip` with its `job_id` and `clip_id`.

Do not report a clip as ready until the job status and output file confirm completion. Avoid creating a second job when a user only asks to inspect or preview an existing job.

## Workspace and output consistency

All clients that need to inspect the same jobs must use the same `SMARTCUT_WORKSPACE`. Configure `POKUAI_OUTPUT_DIR` consistently as well. If clients start servers with different workspaces, one client may report `Job not found` even though the MP4 exists elsewhere.

Jobs and manifests are stored in the configured workspace; MP4 files use the configured output directory. Keep these directories backed up if job history matters.

## Security

- Default Streamable HTTP binds to `127.0.0.1`; keep it local unless you have deliberately configured a secure remote deployment.
- Never expose an unauthenticated MCP or media endpoint directly to the public internet.
- Remote mode requires HTTPS termination, exact host/origin allowlists and a strong `POKUAI_MCP_API_TOKEN` (at least 32 characters).
- Preview URLs are random, short-lived tickets tied to a clip already verified against a completed job manifest. They expire and are invalidated when the MCP process exits.
- Inline video playback depends on the host's MCP Apps support and permission model. A text-only host may return the local output path instead.
- Preview support in this release is for local storage; B2 preview is not enabled.

## Troubleshooting

| Symptom | Check |
|---|---|
| MCP server unavailable | Confirm the executable path, Python environment and client configuration. |
| `Job not found` | Verify both clients use the same `SMARTCUT_WORKSPACE`. |
| yt-dlp executable missing | Add yt-dlp to PATH or set `YTDLP_BINARY` to its full path. |
| Preview does not load | Keep the server running, check loopback-network permission, and request a fresh preview ticket. |
| YouTube download fails | Check internet access, yt-dlp/Deno versions and current source restrictions. |

For setup screenshots, client examples and ready-to-copy natural-language prompts, see [the PokuAI MCP guide](https://pokuai.online/mcp/).

<!-- POKUAI_CROSS_SHELL_COMMANDS_V1 -->
