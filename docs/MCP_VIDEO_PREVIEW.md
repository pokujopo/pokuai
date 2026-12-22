<!-- POKUAI_V025_RELEASE_DOCS -->
# PokuAI MCP Video Preview — v0.2.5

`pokuai_preview_clip(job_id, clip_id)` requests a preview of a completed clip. It does not create or re-render a job.

## How it works

1. PokuAI reads the completed job record and manifest.
2. It verifies that the requested clip exists in the manifest and that its resolved MP4 is inside the configured output directory for that job.
3. It issues a random, expiring preview ticket.
4. The MCP App HTML5 player requests the MP4 using the ticket URL.
5. The media endpoint supports `HEAD` and byte-range requests for browser playback and seeking.

## Transports

- STDIO starts a separate loopback preview HTTP server (default `127.0.0.1:8766`).
- Streamable HTTP serves `/mcp` and `/media/{token}` on the same local HTTP port (default MCP port `8765`).

Keep the corresponding PokuAI process alive while the preview is being watched. Tickets expire after a short period and are invalidated when the server process exits. Request a new preview ticket for an existing clip if necessary; do not re-run SmartCut just to refresh a preview.

## Host requirements

Inline rendering requires an MCP host that supports MCP Apps resources and display modes. For OpenAI desktop hosts, allow the app's requested loopback-network/device permission when prompted. The resource CSP must permit the configured preview origin. Other hosts may show only the tool result and local output path.

The player preserves the media's native aspect ratio (including 9:16 portrait) and provides a host fullscreen request with a browser fullscreen fallback.

## Security boundaries

- The preview tool accepts a job ID and clip ID, not an arbitrary filesystem path.
- The clip must be present in a completed job manifest.
- The MP4 must resolve within the configured job output directory.
- Preview tickets are random, short-lived and process-scoped.
- The media endpoint returns MP4 content with `Accept-Ranges`, `Content-Range`, `Content-Length`, `Cache-Control: no-store` and cross-origin response headers needed by the player.
- Local storage is supported for inline preview; Backblaze B2 preview is not enabled in this release.

Do not expose a loopback preview server publicly without a properly authenticated HTTPS remote deployment.
