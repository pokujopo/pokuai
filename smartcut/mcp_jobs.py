from __future__ import annotations

import json
import logging
import re
import threading
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from .config import Settings
from .input_source import resolve_input_source
from .job_lock import SingleJobLock
from .pipeline import SmartCutPipeline
from .storage import B2Storage, LocalStorage
from .transcription import WhisperTranscriber

log = logging.getLogger(__name__)
_JOB_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_GUARD = threading.RLock()
_RECORDS: dict[str, dict[str, Any]] = {}
_CANCEL_EVENTS: dict[str, threading.Event] = {}
_THREADS: dict[str, threading.Thread] = {}


class JobCancelled(Exception):
    """Raised at a SmartCut cancellation checkpoint."""


def validate_job_options(
    clip_duration_seconds: int,
    max_clips: int,
    aspect_ratio: str,
    framing_style: str,
    caption_template: str,
    watermark_text: str,
) -> dict[str, Any]:
    if isinstance(clip_duration_seconds, bool) or not 15 <= int(clip_duration_seconds) <= 600:
        raise ValueError("clip_duration_seconds must be between 15 and 600.")
    if isinstance(max_clips, bool) or not 1 <= int(max_clips) <= 50:
        raise ValueError("max_clips must be between 1 and 50.")
    if aspect_ratio not in {"9:16", "1:1", "4:5", "16:9"}:
        raise ValueError("Unsupported aspect_ratio. Use 9:16, 1:1, 4:5 or 16:9.")
    framing_values = {
        "auto", "smart_fullscreen_crop", "original_blur_background",
        "clean_canvas", "split_screen", "podcast_cinematic",
    }
    if framing_style not in framing_values:
        raise ValueError("Unsupported framing_style.")
    if caption_template not in {"classic", "bold_highlight", "clean", "boxed"}:
        raise ValueError("Unsupported caption_template.")
    watermark_text = str(watermark_text)[:80]
    return {
        "clip_duration_seconds": int(clip_duration_seconds),
        "max_clips": int(max_clips),
        "aspect_ratio": aspect_ratio,
        "framing_style": framing_style,
        "caption_template": caption_template,
        "watermark_text": watermark_text,
    }


def _jobs_dir(settings: Settings) -> Path:
    return settings.workspace.expanduser() / "mcp_jobs"


def _record_path(settings: Settings, job_id: str) -> Path:
    if not _JOB_ID_RE.fullmatch(job_id):
        raise ValueError("Invalid job_id.")
    return _jobs_dir(settings) / f"{job_id}.json"


def _persist(record: dict[str, Any]) -> None:
    try:
        settings = Settings.from_env()
        destination = _record_path(settings, str(record["job_id"]))
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary = destination.with_suffix(".json.tmp")
        temporary.write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporary.replace(destination)
    except Exception:
        log.exception("Could not persist MCP job state.")


def _update(job_id: str, **changes: Any) -> dict[str, Any]:
    with _GUARD:
        record = _RECORDS[job_id]
        record.update(changes)
        snapshot = dict(record)
    _persist(snapshot)
    return snapshot


def _read_record(job_id: str) -> dict[str, Any] | None:
    if not _JOB_ID_RE.fullmatch(job_id):
        return None
    with _GUARD:
        record = _RECORDS.get(job_id)
        if record is not None:
            return dict(record)
    try:
        path = _record_path(Settings.from_env(), job_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and payload.get("job_id") == job_id:
            if payload.get("status") in {"starting", "running", "cancelling"}:
                payload["status"] = "interrupted"
                payload["error"] = "MCP server stopped before the job completed."
                _persist(payload)
            return payload
    except (OSError, ValueError, TypeError, RuntimeError):
        return None
    return None


def _run_job(
    job_id: str,
    source: dict[str, str],
    options: dict[str, Any],
    cancelled: threading.Event,
) -> None:
    try:
        settings = Settings.from_env()
        settings = replace(settings, max_clips=options["max_clips"])
        settings.workspace.mkdir(parents=True, exist_ok=True)
        settings.output_directory.mkdir(parents=True, exist_ok=True)
        storage = B2Storage(settings) if settings.storage_driver == "b2" else LocalStorage(settings)
        transcriber = WhisperTranscriber(settings)
        pipeline = SmartCutPipeline(settings, storage, transcriber)

        job = {
            "uuid": job_id,
            "source": source,
            "output_settings": {
                "aspect_ratio": options["aspect_ratio"],
                "framing": "auto",
                "framing_style": (
                    None if options["framing_style"] == "auto" else options["framing_style"]
                ),
                "zoom": 1.0,
                "crop_x": 50.0,
                "crop_y": 50.0,
            },
            "editing_settings": {
                "clip_duration_seconds": options["clip_duration_seconds"],
                "captions_enabled": options["captions_enabled"],
                "caption_template": options["caption_template"],
            },
            "design_settings": {"template": "none"},
            "brand_settings": {
                "watermark_enabled": options["watermark_enabled"],
                "watermark_text": options["watermark_text"],
            },
            "caption_settings": {
                "language": "auto",
                "platform": "YouTube Shorts",
                "tone": "engaging",
                "length": "long",
                "include_emojis": False,
                "include_hashtags": True,
                "generate_social_caption": True,
            },
        }

        def report_progress(value: int, stage: str) -> None:
            _update(job_id, status="running", progress=int(value), stage=str(stage))

        def check_cancelled() -> None:
            if cancelled.is_set():
                raise JobCancelled("Job cancellation requested by the user.")

        _update(job_id, status="running", progress=1, stage="starting")
        with SingleJobLock(settings.workspace / ".pokuai-job.lock"):
            clips = pipeline.process(job, report_progress, check_cancelled)

        manifest_path = settings.workspace / job_id / "manifest.json"
        _update(
            job_id,
            status="completed",
            progress=100,
            stage="completed",
            clips_created=len(clips),
            manifest_path=str(manifest_path.resolve()),
            output_directory=(
                str((settings.output_directory / job_id).resolve())
                if settings.storage_driver == "local" else None
            ),
            error=None,
        )
    except JobCancelled as exc:
        _update(job_id, status="cancelled", stage="cancelled", error=str(exc))
    except Exception as exc:
        log.exception("MCP SmartCut job %s failed.", job_id)
        _update(job_id, status="failed", stage="failed", error=str(exc)[:1000])


def create_clips_job(
    video_source: str,
    *,
    clip_duration_seconds: int = 120,
    max_clips: int = 5,
    aspect_ratio: str = "9:16",
    framing_style: str = "auto",
    captions_enabled: bool = True,
    caption_template: str = "bold_highlight",
    watermark_enabled: bool = True,
    watermark_text: str = "POKUAI",
) -> dict[str, Any]:
    """Validate a local file/YouTube URL and queue SmartCut in a worker thread."""
    if not isinstance(video_source, str) or not video_source.strip():
        raise ValueError("video_source is required.")
    options = validate_job_options(
        clip_duration_seconds, max_clips, aspect_ratio, framing_style,
        caption_template, watermark_text,
    )
    options["captions_enabled"] = bool(captions_enabled)
    options["watermark_enabled"] = bool(watermark_enabled)
    source = resolve_input_source(video_source)
    if source["type"] == "local_file":
        suffix = Path(source["path"]).suffix.lower()
        if suffix not in {
            ".mp4", ".m4v", ".mov", ".mkv", ".avi", ".webm",
            ".mpeg", ".mpg", ".wmv", ".mts", ".m2ts", ".3gp", ".ts",
        }:
            raise ValueError("Unsupported local video extension. Provide a common video file such as MP4, MOV, MKV or WEBM.")
    job_id = uuid4().hex
    record = {
        "job_id": job_id,
        "status": "starting",
        "progress": 0,
        "stage": "queued",
        "source_type": source["type"],
        "source": source.get("url") or source.get("path"),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "clips_created": 0,
        "manifest_path": None,
        "output_directory": None,
        "error": None,
    }
    event = threading.Event()
    thread = threading.Thread(
        target=_run_job, args=(job_id, source, options, event),
        name=f"pokuai-mcp-{job_id[:8]}", daemon=True,
    )
    with _GUARD:
        _RECORDS[job_id] = record
        _CANCEL_EVENTS[job_id] = event
        _THREADS[job_id] = thread
    _persist(dict(record))
    thread.start()
    return {"accepted": True, **record}


def get_job_status(job_id: str) -> dict[str, Any]:
    record = _read_record(job_id)
    if not record:
        return {"error": "Job not found.", "job_id": job_id}
    return record


def list_job_clips(job_id: str) -> dict[str, Any]:
    record = _read_record(job_id)
    if not record:
        return {"error": "Job not found.", "job_id": job_id, "clips": []}
    if record.get("status") != "completed":
        return {"job_id": job_id, "status": record.get("status"), "clips": []}
    try:
        manifest_path = Path(str(record["manifest_path"])).resolve()
        expected_root = Settings.from_env().workspace.resolve()
        if expected_root not in manifest_path.parents or manifest_path.name != "manifest.json":
            raise ValueError("Stored manifest path is outside the PokuAI workspace.")
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        clips = manifest.get("clips", [])
        if not isinstance(clips, list):
            raise ValueError("Job manifest contains an invalid clips list.")
        return {"job_id": job_id, "status": "completed", "clips": clips}
    except Exception as exc:
        return {"job_id": job_id, "status": "failed", "clips": [], "error": str(exc)}


def cancel_job(job_id: str) -> dict[str, Any]:
    record = _read_record(job_id)
    if not record:
        return {"success": False, "job_id": job_id, "error": "Job not found."}
    if record.get("status") not in {"starting", "running", "cancelling"}:
        return {"success": False, "job_id": job_id, "status": record.get("status"), "error": "Job is not running."}
    with _GUARD:
        event = _CANCEL_EVENTS.get(job_id)
    if event is None:
        return {"success": False, "job_id": job_id, "error": "Job is no longer active in this MCP process."}
    event.set()
    _update(job_id, status="cancelling", stage="cancellation_requested")
    return {"success": True, "job_id": job_id, "status": "cancelling"}
