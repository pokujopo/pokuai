from __future__ import annotations
from dataclasses import replace

import json
import logging
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from .config import Settings
from .media import check_media_tools, download_youtube, get_duration, get_video_info
from .rendering import render_clip, resolve_output_settings
from .selection import (
    create_fixed_duration_candidates,
    generate_clip_metadata,
    resolve_editing_settings,
    select_highlights,
)
from .storage import B2Storage
from .transcription import WhisperTranscriber

log = logging.getLogger(__name__)


class SmartCutPipeline:
    def __init__(self, settings: Settings, storage: B2Storage, transcriber: WhisperTranscriber):
        self.settings = settings
        self.storage = storage
        self.transcriber = transcriber

    def process(
        self,
        job: dict,
        report_progress: Callable[[int, str], None],
        check_cancelled: Callable[[], None],
    ) -> list[dict]:
        job_uuid = job["uuid"]
        source = job.get("source") or {}
        output_settings = resolve_output_settings(
            job.get("output_settings"),
            self.settings,
        )
        design_settings = job.get("design_settings") or {}
        brand_settings = job.get("brand_settings") or {}
        caption_settings = job.get("caption_settings") or {}

        job_dir = self.settings.workspace / job_uuid
        input_dir = job_dir / "input"
        output_dir = job_dir / "output"
        input_dir.mkdir(parents=True, exist_ok=True)
        output_dir.mkdir(parents=True, exist_ok=True)

        check_media_tools(self.settings, require_downloader=(source.get("type") == "youtube"))
        check_cancelled()

        report_progress(5, "starting")
        source_path = self._resolve_source(source, input_dir, job_uuid)
        check_cancelled()

        report_progress(25, "downloading")
        video_info = get_video_info(source_path, self.settings)
        duration = get_duration(source_path, self.settings)
        log.info(
            "Job %s source video: %sx%s duration=%.2fs",
            job_uuid, video_info["width"], video_info["height"], duration,
        )
        editing_settings = resolve_editing_settings(
            job.get("editing_settings")
        )
        clip_duration = editing_settings["clip_duration_seconds"]

        rows: list[dict] = []
        all_words: list[dict] = []
        selected: list[dict] = []

        # Speech and language detection happen automatically in the backend.
        if video_info.get("has_audio", True):
            report_progress(35, "transcribing")
            rows, all_words = self.transcriber.transcribe(source_path)
            check_cancelled()
        else:
            log.info("Source video has no audio track; skipping transcription.")

        speech_detected = bool(rows)
        detected_language = getattr(
            self.transcriber, "detected_language", None
        )

        if speech_detected:
            # Apply the user's preferred clip length to speech-based highlights.
            min_clip_seconds = max(
                15, int(clip_duration * 0.75)
            )
            max_clip_seconds = min(
                600,
                max(
                    min_clip_seconds,
                    int(clip_duration * 1.25),
                ),
            )

            selection_settings = replace(
                self.settings,
                target_clip_seconds=clip_duration,
                min_clip_seconds=min_clip_seconds,
                max_clip_seconds=max_clip_seconds,
            )

            report_progress(50, "selecting_highlights")
            selected = select_highlights(
                rows,
                duration,
                selection_settings,
            )

        if selected:
            selection_method = "speech_highlights"
            log.info(
                "Job %s detected speech (language=%s) and selected %s highlight(s).",
                job_uuid,
                detected_language,
                len(selected),
            )
        else:
            # No speech or no suitable highlight: create continuous segments.
            report_progress(50, "selecting_highlights")
            selected = create_fixed_duration_candidates(
                duration=duration,
                clip_duration_seconds=clip_duration,
                max_clips=self.settings.max_clips,
            )
            selection_method = "fixed_duration"

            log.info(
                "Job %s is using automatic duration splitting: "
                "%s clip(s), approximately %ss each.",
                job_uuid,
                len(selected),
                clip_duration,
            )

        if not selected:
            raise RuntimeError("No suitable clips could be created from this video.")

        # Selection ranks by relevance; rendered files must follow source-video time.
        selected.sort(key=lambda item: item["start_seconds"])

        # Generate metadata for each selected clip before rendering its graphics.
        selected = generate_clip_metadata(
            selected,
            rows,
            self.settings,
            caption_settings=caption_settings,
            detected_language=detected_language,
        )

        log.info(
            "Job %s prepared metadata for %s selected clips.",
            job_uuid,
            len(selected),
        )

        rendered: list[tuple[dict, Path]] = []
        total = len(selected)
        for index, clip in enumerate(selected, start=1):
            check_cancelled()
            log.info(
                "Job %s rendering clip %s/%s: %s",
                job_uuid, index, total, clip.get("title", "Highlight"),
            )
            try:
                output = render_clip(
                    source_path,
                    clip,
                    index,
                    all_words,
                    video_info,
                    output_dir,
                    self.settings,
                    output_settings,
                    editing_settings,
                    design_settings,
                    brand_settings,
                )
                rendered.append((clip, output))
            except Exception:
                log.exception("Job %s clip %s render failed.", job_uuid, index)
            progress = 55 + int((index / total) * 25)
            report_progress(min(80, progress), "rendering")

        if not rendered:
            raise RuntimeError("All selected clips failed during FFmpeg rendering.")

        results: list[dict] = []
        total_rendered = len(rendered)
        for index, (clip, output_path) in enumerate(rendered, start=1):
            check_cancelled()
            clip_id = f"{job_uuid}-clip-{index:03d}"
            uploaded = self.storage.upload_clip(output_path, job_uuid, clip_id)
            self.storage.verify_public_video(uploaded["video_url"])

            results.append({
                "clip_id": clip_id,
                "object_key": uploaded["object_key"],
                "video_url": uploaded["video_url"],
                "caption": (
                    clip.get("social_caption")
                    or clip.get("description")
                    if clip.get("metadata_status") == "ready_for_review"
                    else ""
                ),
                "title": clip.get("title") or "SmartCut highlight",
                "description": clip.get("description") or "",
                "hashtags": clip.get("hashtags") or [],
                "overlay_subtitle": clip.get("overlay_subtitle") or "",
                "metadata_source": clip.get("metadata_source") or "fallback",
                "metadata_status": clip.get("metadata_status") or "needs_review",
                "reason": clip.get("reason") or "SmartCut selected highlight",
                "selection_method": clip.get("source", "local"),
                "score": round(float(clip.get("score", 0)), 2),
                "start_seconds": round(float(clip["start_seconds"]), 2),
                "end_seconds": round(float(clip["end_seconds"]), 2),
                "duration_seconds": round(
                    float(clip["end_seconds"]) - float(clip["start_seconds"]), 2
                ),
                "size_bytes": uploaded["size_bytes"],
            })
            progress = 82 + int((index / total_rendered) * 13)
            report_progress(min(95, progress), "uploading")

        check_cancelled()
        report_progress(97, "importing")

        manifest = {
            "status": (
                "completed" if getattr(self.storage, "driver", "b2") == "local"
                else "ready_for_laravel_callback"
            ),
            "storage_driver": getattr(self.storage, "driver", "b2"),
            "job_id": job_uuid,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "video_processing": {
                "source_type": source.get("type"),
                "source_file": source_path.name,
                "output_resolution": (
                    f"{output_settings['width']}x{output_settings['height']}"
                ),
                "aspect_ratio": output_settings["aspect_ratio"],
                "framing": output_settings["framing"],
                "framing_style": output_settings.get("framing_style"),
                "design_template": design_settings.get("template", "none"),
                "watermark_enabled": brand_settings.get("watermark_enabled", True),
                "watermark_position": brand_settings.get("watermark_position", "top_right"),
                "selection_method": selection_method,
                "clip_duration_seconds": editing_settings["clip_duration_seconds"],
                "caption_template": editing_settings["caption_template"],
                "caption_position": editing_settings["caption_position"],
                "caption_size": editing_settings["caption_size"],
                "captions_enabled": editing_settings["captions_enabled"],
                "zoom": output_settings["zoom"],
                "crop_x": output_settings["crop_x"],
                "crop_y": output_settings["crop_y"],
                "clips_selected": len(selected),
                "clips_uploaded": len(results),
            },
            "clips": results,
        }
        (job_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        return results

    def _resolve_source(self, source: dict, input_dir: Path, job_uuid: str) -> Path:
        source_type = source.get("type")
        if source_type == "local_file":
            raw_path = source.get("path")
            if not isinstance(raw_path, str) or not raw_path.strip():
                raise ValueError("Local video source is missing its file path.")
            original = Path(raw_path).expanduser().resolve()
            if not original.is_file():
                raise FileNotFoundError(f"Local video file was not found: {original}")
            destination = input_dir / f"source{original.suffix.lower()}"
            if original != destination.resolve():
                shutil.copy2(original, destination)
            if destination.stat().st_size <= 0:
                raise RuntimeError("Local source video is empty.")
            return destination

        if source_type == "youtube":
            url = source.get("url")
            if not isinstance(url, str) or not url:
                raise ValueError("YouTube job is missing its source URL.")
            return download_youtube(url, input_dir, self.settings)

        if source_type == "upload":
            bucket = source.get("bucket")
            key = source.get("object_key")
            filename = Path(source.get("filename") or "original-video.mp4").name
            if not bucket or not key:
                raise ValueError("Upload job is missing its private B2 source bucket or object key.")
            destination = input_dir / f"uploaded-{filename}"
            return self.storage.download_source(bucket, key, destination)

        raise ValueError(f"Unsupported SmartCut source type: {source_type}")
