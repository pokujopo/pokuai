from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from .config import Settings
from .pipeline import SmartCutPipeline
from .storage import B2Storage, LocalStorage
from .transcription import WhisperTranscriber
from .input_source import resolve_input_source


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pokuai smartcut",
        usage="pokuai smartcut VIDEO [OPTIONS]",
        description="Create short clips from a local video file or supported YouTube URL.",
    )
    parser.add_argument("video", nargs="?", help="Path to the source video")
    parser.add_argument(
        "--input", dest="input_option",
        help="Legacy input option; prefer the positional VIDEO argument",
    )
    parser.add_argument("--workspace", help="Temporary job workspace directory")
    parser.add_argument("--output-dir", help="Directory for completed clips")
    parser.add_argument("--storage", choices=("local", "b2"), help="Output storage driver (default: local)")
    parser.add_argument("--whisper-model", help="Whisper model name (default from .env or small)")
    parser.add_argument("--whisper-device", choices=("auto", "cpu", "cuda"), help="Whisper device selection")
    parser.add_argument("--whisper-threads", type=int, help="CPU threads used by Whisper")
    parser.add_argument("--beam-size", type=int, help="Whisper beam size (1-10)")
    parser.add_argument("--ffmpeg-threads", type=int, help="FFmpeg/filter threads")
    parser.add_argument("--ffmpeg-preset", choices=("ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"), help="x264 speed/size preset")
    parser.add_argument("--clip-duration", type=int, default=120, help="Target clip length in seconds (15-600)")
    parser.add_argument("--max-clips", type=int, default=5, help="Maximum speech-highlight clips (1-50)")
    parser.add_argument("--aspect-ratio", choices=("9:16", "1:1", "4:5", "16:9"), default="9:16")
    # POKUAI_FRAMING_FLAGS_V1
    # A framing style is an explicit override. With no style flag, preserve
    # the engine's existing default behavior (framing_style=None).
    framing_group = parser.add_mutually_exclusive_group()
    framing_group.add_argument(
        "--facetrace",
        dest="framing_style",
        action="store_const",
        const="smart_fullscreen_crop",
        help="Track the detected face and crop to a full 9:16 (or selected) frame; no blurred background.",
    )
    framing_group.add_argument(
        "--blur", "--brur",
        dest="framing_style",
        action="store_const",
        const="original_blur_background",
        help="Use the original blurred-background framing style.",
    )
    framing_group.add_argument(
        "--clean-canvas",
        dest="framing_style",
        action="store_const",
        const="clean_canvas",
        help="Use the clean-canvas framing style.",
    )
    framing_group.add_argument(
        "--split-screen",
        dest="framing_style",
        action="store_const",
        const="split_screen",
        help="Use the split-screen framing style.",
    )
    framing_group.add_argument(
        "--podcast-cinematic",
        dest="framing_style",
        action="store_const",
        const="podcast_cinematic",
        help="Use the podcast-cinematic framing style.",
    )
    framing_group.add_argument(
        "--framing-style",
        dest="framing_style",
        choices=(
            "original_blur_background",
            "smart_fullscreen_crop",
            "clean_canvas",
            "split_screen",
            "podcast_cinematic",
        ),
        help="Set an explicit framing style by its engine name.",
    )
    parser.set_defaults(framing_style=None)
    parser.add_argument(
        "--framing",
        choices=("auto", "crop", "fit", "blur"),
        default="auto",
        help="Base framing behavior when no specialized framing style is selected.",
    )
    parser.add_argument("--zoom", type=float, default=1.0, help="Crop zoom (1.0-3.0).")
    parser.add_argument("--crop-x", type=float, default=50.0, help="Horizontal crop anchor (0-100).")
    parser.add_argument("--crop-y", type=float, default=50.0, help="Vertical crop anchor (0-100).")
    parser.add_argument(
        "--design-template",
        choices=("none", "news_bulletin", "news_interview", "podcast_pro", "tech_brief", "creator_studio", "documentary_pro", "news_update"),
        default="none",
    )
    parser.add_argument("--caption-template", choices=("classic", "bold_highlight", "clean", "boxed"), default="bold_highlight")
    parser.add_argument("--no-captions", action="store_true")
    parser.add_argument("--no-watermark", action="store_true")
    parser.add_argument("--watermark-text", default="POKUAI")
    parser.add_argument("--log-level", default="INFO", choices=("DEBUG", "INFO", "WARNING", "ERROR"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    input_value = args.input_option or args.video
    if not input_value:
        build_parser().error("the following arguments are required: VIDEO")

    try:
        source = resolve_input_source(input_value)
    except (ValueError, FileNotFoundError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    input_label = source.get("path") or source.get("url")
    if not 15 <= args.clip_duration <= 600:
        print("ERROR: --clip-duration must be between 15 and 600 seconds.", file=sys.stderr)
        return 2
    if not 1 <= args.max_clips <= 50:
        print("ERROR: --max-clips must be between 1 and 50.", file=sys.stderr)
        return 2

    settings = Settings.from_env()
    overrides = {}
    if args.workspace:
        overrides["workspace"] = Path(args.workspace).expanduser()
    if args.output_dir:
        overrides["output_directory"] = Path(args.output_dir).expanduser()
    if args.whisper_model:
        overrides["whisper_model"] = args.whisper_model
    if args.whisper_device:
        overrides["whisper_device"] = args.whisper_device
    if args.whisper_threads is not None:
        if not 1 <= args.whisper_threads <= 64:
            print("ERROR: --whisper-threads must be between 1 and 64.", file=sys.stderr)
            return 2
        overrides["whisper_cpu_threads"] = args.whisper_threads
    if args.beam_size is not None:
        if not 1 <= args.beam_size <= 10:
            print("ERROR: --beam-size must be between 1 and 10.", file=sys.stderr)
            return 2
        overrides["whisper_beam_size"] = args.beam_size
    if args.ffmpeg_threads is not None:
        if not 1 <= args.ffmpeg_threads <= 64:
            print("ERROR: --ffmpeg-threads must be between 1 and 64.", file=sys.stderr)
            return 2
        overrides["ffmpeg_threads"] = args.ffmpeg_threads
    if args.ffmpeg_preset:
        overrides["ffmpeg_preset"] = args.ffmpeg_preset
    overrides["max_clips"] = args.max_clips
    if args.storage:
        overrides["storage_driver"] = args.storage
    if overrides:
        settings = replace(settings, **overrides)

    settings.workspace.mkdir(parents=True, exist_ok=True)
    settings.output_directory.mkdir(parents=True, exist_ok=True)

    storage = B2Storage(settings) if settings.storage_driver == "b2" else LocalStorage(settings)
    transcriber = WhisperTranscriber(settings)
    pipeline = SmartCutPipeline(settings, storage, transcriber)
    job_uuid = uuid4().hex

    job = {
        "uuid": job_uuid,
        "source": source,
        "output_settings": {
            "aspect_ratio": args.aspect_ratio,
            "framing": args.framing,
            "framing_style": args.framing_style,
            "zoom": args.zoom,
            "crop_x": args.crop_x,
            "crop_y": args.crop_y,
        },
        "editing_settings": {
            "clip_duration_seconds": args.clip_duration,
            "captions_enabled": not args.no_captions,
            "caption_template": args.caption_template,
        },
        "design_settings": {"template": args.design_template},
        "brand_settings": {
            "watermark_enabled": not args.no_watermark,
            "watermark_text": args.watermark_text,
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

    def progress(value: int, stage: str) -> None:
        print(f"[{value:3d}%] {stage}", flush=True)

    def check_cancelled() -> None:
        return None

    print(f"PokuAI SmartCut job: {job_uuid}")
    print(f"Input: {input_label}")
    print(f"Storage: {settings.storage_driver}")
    try:
        from .job_lock import SingleJobLock
        with SingleJobLock(settings.workspace / ".pokuai-job.lock"):
            clips = pipeline.process(job, progress, check_cancelled)
    except KeyboardInterrupt:
        print("\nProcessing interrupted by user.", file=sys.stderr)
        return 130
    except Exception as exc:
        logging.exception("PokuAI local processing failed")
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    manifest_path = settings.workspace / job_uuid / "manifest.json"
    print("\nPokuAI processing completed.")
    print(f"Clips created: {len(clips)}")
    print(f"Manifest: {manifest_path.resolve()}")
    if settings.storage_driver == "local":
        print(f"Output directory: {(settings.output_directory / job_uuid).resolve()}")
        for clip in clips:
            print(f" - {clip.get('video_url')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
