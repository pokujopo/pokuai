from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path

from .config import Settings


log = logging.getLogger(__name__)


def run_cmd(command: list[str], label: str, timeout: int | None = None) -> subprocess.CompletedProcess:
    result = subprocess.run(
        command,
        capture_output=True,
        text=True,
        errors="replace",
        timeout=timeout,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout)[-6000:]
        raise RuntimeError(f"{label} failed: {detail}")
    return result


def check_media_tools(settings: Settings, require_downloader: bool = False) -> None:
    binaries = [settings.ffmpeg, settings.ffprobe]
    if require_downloader:
        binaries.append(settings.ytdlp)
    for binary in binaries:
        if shutil.which(binary) is None and not Path(binary).exists():
            raise RuntimeError(f"Required executable not found: {binary}")


def get_duration(video_path: Path, settings: Settings) -> float:
    result = run_cmd([
        settings.ffprobe, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(video_path),
    ], "Probing video duration")
    duration = float(result.stdout.strip())
    if duration <= 0:
        raise RuntimeError("Video duration is invalid.")
    return duration


def get_video_info(video_path: Path, settings: Settings) -> dict:
    result = run_cmd([
        settings.ffprobe, "-v", "error", "-show_entries",
        "stream=codec_type,width,height", "-of", "json", str(video_path),
    ], "Inspecting video streams")
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not video_stream:
        raise RuntimeError("Video stream was not found in the source file.")
    width = int(video_stream.get("width") or 0)
    height = int(video_stream.get("height") or 0)
    if width <= 0 or height <= 0:
        raise RuntimeError("Video dimensions are invalid.")
    return {
        "width": width,
        "height": height,
        "has_audio": any(s.get("codec_type") == "audio" for s in streams),
    }


def download_youtube(url: str, job_dir: Path, settings: Settings) -> Path:
    """Use yt-dlp without account cookies, IP forcing, or browser session credentials.

    YouTube may still reject automated access. In that case, users should provide
    a video file or an authorized direct media source instead of session cookies.
    """
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ValueError("Only HTTPS source URLs are accepted.")

    if shutil.which(settings.ytdlp) is None and not Path(settings.ytdlp).exists():
        raise RuntimeError(f"yt-dlp executable not found: {settings.ytdlp}")

    job_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(job_dir / "youtube_source.%(ext)s")
    command = [
        settings.ytdlp,
        "--no-playlist",
        "-f", "bestvideo[height<=400]+bestaudio/best[height<=400]",
        "--merge-output-format", "mp4",
        "--remux-video", "mp4",
        "-o", output_template,
        url,
    ]

    deno = shutil.which("deno")
    if deno:
        command[1:1] = ["--js-runtimes", f"deno:{deno}"]

    log.info("Downloading source with yt-dlp using unauthenticated access.")
    run_cmd(command, "yt-dlp download")

    expected = job_dir / "youtube_source.mp4"
    if expected.exists() and expected.stat().st_size > 0:
        return expected

    candidates = sorted(
        p for p in job_dir.glob("youtube_source.*")
        if p.is_file() and p.suffix.lower() in {".mp4", ".mkv", ".webm", ".mov", ".m4v"}
    )
    if candidates:
        return candidates[0]

    raise FileNotFoundError("yt-dlp finished but no downloaded video was found.")
