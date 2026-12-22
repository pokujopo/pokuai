from __future__ import annotations

import atexit
import json
import logging
import re
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit

from .config import Settings
from .mcp_jobs import _JOB_ID_RE, _read_record

log = logging.getLogger(__name__)
_TOKEN_TTL_SECONDS = 30 * 60
_CHUNK_SIZE = 256 * 1024
_TICKETS: dict[str, tuple[Path, float, dict]] = {}
_TICKETS_LOCK = threading.RLock()
_LOCAL_SERVER: ThreadingHTTPServer | None = None


def _manifest_clip(job_id: str, clip_id: str) -> tuple[Path, dict, dict]:
    if not isinstance(job_id, str) or not _JOB_ID_RE.fullmatch(job_id):
        raise ValueError("Invalid PokuAI job_id.")
    if not isinstance(clip_id, str) or not re.fullmatch(r"[0-9a-f]{32}-clip-\d{3}", clip_id):
        raise ValueError("Invalid PokuAI clip_id.")

    record = _read_record(job_id)
    if not record or record.get("status") != "completed":
        raise ValueError("PokuAI job is not completed or could not be found.")

    settings = Settings.from_env()
    if settings.storage_driver != "local":
        raise ValueError("Inline local preview currently supports PokuAI local storage. B2 preview support is not enabled yet.")

    manifest_raw = record.get("manifest_path")
    if not isinstance(manifest_raw, str) or not manifest_raw:
        raise ValueError("Completed PokuAI job has no manifest path.")
    manifest_path = Path(manifest_raw).expanduser().resolve(strict=True)
    workspace_root = settings.workspace.expanduser().resolve()
    expected_job_dir = (workspace_root / job_id).resolve()
    if manifest_path.name != "manifest.json" or manifest_path.parent != expected_job_dir:
        raise PermissionError("PokuAI manifest is outside the expected job workspace.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or manifest.get("job_id") != job_id or manifest.get("status") != "completed":
        raise ValueError("PokuAI manifest does not match a completed job.")
    clips = manifest.get("clips")
    if not isinstance(clips, list):
        raise ValueError("PokuAI manifest has an invalid clips list.")
    clip = next((item for item in clips if isinstance(item, dict) and item.get("clip_id") == clip_id), None)
    if clip is None:
        raise ValueError("Clip ID was not found in the verified PokuAI manifest.")

    raw_video = clip.get("video_url")
    if not isinstance(raw_video, str) or not raw_video:
        raise ValueError("The selected PokuAI clip has no local video path.")
    parsed = urlsplit(raw_video)
    # Windows drive paths such as C:\\Videos\\clip.mp4 are parsed
    # by urlsplit() as a URI with scheme "c", not as a URL.
    windows_drive_path = bool(re.match(r"^[A-Za-z]:[\\/]", raw_video))
    if not windows_drive_path and (parsed.scheme or parsed.netloc):
        raise ValueError("The selected clip is not stored as a local file.")
    video_path = Path(raw_video).expanduser().resolve(strict=True)
    output_root = (settings.output_directory.expanduser().resolve() / job_id).resolve()
    if output_root not in video_path.parents or video_path.suffix.lower() != ".mp4":
        raise PermissionError("Clip path is outside the PokuAI job output directory.")
    if not video_path.is_file() or video_path.stat().st_size <= 0:
        raise FileNotFoundError("PokuAI clip file is missing or empty.")
    return video_path, clip, manifest


def issue_preview_ticket(job_id: str, clip_id: str, preview_base_url: str) -> dict:
    """Create a short-lived, unguessable playback URL for a manifest-owned clip."""
    video_path, clip, manifest = _manifest_clip(job_id, clip_id)
    base = preview_base_url.rstrip("/")
    if not base.startswith(("http://127.0.0.1:", "http://localhost:", "https://")):
        raise ValueError("Preview base URL must be localhost HTTP or HTTPS.")

    token = secrets.token_urlsafe(32)
    expires_at = time.time() + _TOKEN_TTL_SECONDS
    processing = manifest.get("video_processing") or {}
    with _TICKETS_LOCK:
        now = time.time()
        expired = [key for key, (_, expiry, _) in _TICKETS.items() if expiry <= now]
        for key in expired:
            _TICKETS.pop(key, None)
        _TICKETS[token] = (video_path, expires_at, {"job_id": job_id, "clip_id": clip_id})

    stat = video_path.stat()
    return {
        "status": "preview_ready",
        "job_id": job_id,
        "clip_id": clip_id,
        "title": str(clip.get("title") or "PokuAI clip")[:180],
        "duration_seconds": float(clip.get("duration_seconds") or 0),
        "size_bytes": stat.st_size,
        "resolution": processing.get("output_resolution"),
        "aspect_ratio": processing.get("aspect_ratio"),
        "captions_enabled": bool(processing.get("captions_enabled")),
        "caption_template": processing.get("caption_template"),
        "watermark_enabled": bool(processing.get("watermark_enabled", True)),
        "metadata_status": clip.get("metadata_status"),
        "output_path": str(video_path),
        "manifest_path": str((Settings.from_env().workspace.expanduser() / job_id / "manifest.json").resolve()),
        "stream_url": f"{base}/media/{token}",
        "expires_in_seconds": _TOKEN_TTL_SECONDS,
    }


def lookup_ticket(token: str) -> Path | None:
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{40,64}", token):
        return None
    with _TICKETS_LOCK:
        ticket = _TICKETS.get(token)
        if not ticket:
            return None
        path, expires_at, _metadata = ticket
        if expires_at <= time.time():
            _TICKETS.pop(token, None)
            return None
        try:
            if not path.is_file() or path.stat().st_size <= 0:
                _TICKETS.pop(token, None)
                return None
        except OSError:
            _TICKETS.pop(token, None)
            return None
        return path


def parse_byte_range(range_header: str | None, size: int) -> tuple[int, int, int] | None:
    """Return (status, start, end); None means an unsatisfiable range."""
    if size <= 0:
        return None
    if not range_header:
        return 200, 0, size - 1
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header.strip())
    if not match:
        return None
    start_raw, end_raw = match.groups()
    if not start_raw and not end_raw:
        return None
    if not start_raw:
        suffix = int(end_raw)
        if suffix <= 0:
            return None
        start = max(0, size - suffix)
        end = size - 1
    else:
        start = int(start_raw)
        end = int(end_raw) if end_raw else size - 1
        if start >= size or end < start:
            return None
        end = min(end, size - 1)
    return 206, start, end


def _iter_file(path: Path, start: int, length: int) -> Iterator[bytes]:
    with path.open("rb") as handle:
        handle.seek(start)
        remaining = length
        while remaining > 0:
            chunk = handle.read(min(_CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def media_headers(path: Path, status: int, start: int, end: int) -> dict[str, str]:
    size = path.stat().st_size
    length = end - start + 1
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(length),
        "Cache-Control": "private, no-store, max-age=0",
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "cross-origin",
        "Access-Control-Allow-Origin": "*",
        "Access-Control-Expose-Headers": "Accept-Ranges, Content-Length, Content-Range",
        "Content-Disposition": f'inline; filename="{path.name}"',
        "Referrer-Policy": "no-referrer",
    }
    if status == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    return headers


def starlette_media_response(token: str, method: str, range_header: str | None):
    from starlette.responses import Response, StreamingResponse

    path = lookup_ticket(token)
    if path is None:
        return Response("Preview link is invalid or expired.", status_code=404, headers={"Cache-Control": "no-store"})
    size = path.stat().st_size
    parsed = parse_byte_range(range_header, size)
    if parsed is None:
        return Response("Requested byte range is not satisfiable.", status_code=416, headers={"Content-Range": f"bytes */{size}", "Cache-Control": "no-store"})
    status, start, end = parsed
    headers = media_headers(path, status, start, end)
    if method.upper() == "HEAD":
        return Response(status_code=status, headers=headers, media_type="video/mp4")
    return StreamingResponse(_iter_file(path, start, end - start + 1), status_code=status, headers=headers, media_type="video/mp4")


def start_local_preview_server(host: str = "127.0.0.1", port: int = 8766) -> str:
    """Start a loopback-only HTTP media server for STDIO MCP clients."""
    global _LOCAL_SERVER
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Local preview server must bind to loopback only.")
    if not 1 <= int(port) <= 65535:
        raise ValueError("Preview port must be between 1 and 65535.")
    if _LOCAL_SERVER is not None:
        return f"http://127.0.0.1:{_LOCAL_SERVER.server_address[1]}"

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:
            log.debug("PokuAI preview HTTP: " + fmt, *args)

        def _handle(self, head_only: bool) -> None:
            parsed = urlsplit(self.path)
            pieces = parsed.path.split("/")
            if len(pieces) != 3 or pieces[1] != "media":
                self.send_error(404)
                return
            token = pieces[2]
            path = lookup_ticket(token)
            if path is None:
                self.send_error(404, "Preview link is invalid or expired")
                return
            size = path.stat().st_size
            range_header = self.headers.get("Range")
            byte_range = parse_byte_range(range_header, size)
            if byte_range is None:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status, start, end = byte_range
            self.send_response(status)
            self.send_header("Content-Type", "video/mp4")
            for name, value in media_headers(path, status, start, end).items():
                self.send_header(name, value)
            self.end_headers()
            if head_only:
                return
            try:
                for chunk in _iter_file(path, start, end - start + 1):
                    self.wfile.write(chunk)
            except (BrokenPipeError, ConnectionResetError):
                return

        def do_GET(self) -> None:
            self._handle(False)

        def do_HEAD(self) -> None:
            self._handle(True)

    try:
        _LOCAL_SERVER = ThreadingHTTPServer((host, int(port)), Handler)
    except OSError as exc:
        raise RuntimeError(f"Could not start PokuAI preview server on {host}:{port}: {exc}") from exc
    _LOCAL_SERVER.daemon_threads = True
    thread = threading.Thread(target=_LOCAL_SERVER.serve_forever, name="pokuai-preview-http", daemon=True)
    thread.start()
    atexit.register(_LOCAL_SERVER.shutdown)
    actual_port = int(_LOCAL_SERVER.server_address[1])
    log.info("PokuAI local preview server listening on %s:%s", host, actual_port)
    return f"http://127.0.0.1:{actual_port}"
