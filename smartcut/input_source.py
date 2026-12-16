from __future__ import annotations

from pathlib import Path
from urllib.parse import parse_qs, urlparse


YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}


def resolve_input_source(value: str) -> dict:
    """Resolve a local video path or supported HTTPS YouTube URL."""

    if not isinstance(value, str) or not value.strip():
        raise ValueError("Provide a local video file path or a YouTube URL.")

    raw = value.strip()

    if "://" in raw:
        parsed = urlparse(raw)
        host = (parsed.hostname or "").lower()

        if parsed.scheme.lower() != "https":
            raise ValueError("YouTube links must use HTTPS.")

        if host not in YOUTUBE_HOSTS:
            raise ValueError(
                "Unsupported URL. Use youtube.com, youtu.be, "
                "or provide a local video file."
            )

        parts = [part for part in parsed.path.split("/") if part]

        if host == "youtu.be":
            video_id = parts[0] if parts else ""
        elif parsed.path.rstrip("/") == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif len(parts) >= 2 and parts[0] in {"shorts", "live", "embed"}:
            video_id = parts[1]
        else:
            video_id = ""

        if not video_id:
            raise ValueError(
                "The YouTube URL does not contain a recognizable video ID."
            )

        return {
            "type": "youtube",
            "url": raw,
        }

    video_path = Path(raw).expanduser().resolve()

    if not video_path.is_file():
        raise FileNotFoundError(
            f"Input video does not exist: {video_path}"
        )

    if video_path.stat().st_size <= 0:
        raise ValueError(f"Input video is empty: {video_path}")

    return {
        "type": "local_file",
        "path": str(video_path),
    }
