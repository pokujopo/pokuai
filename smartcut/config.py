from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _bounded_int_env(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"{name} must be an integer.") from exc
    if not minimum <= value <= maximum:
        raise RuntimeError(f"{name} must be between {minimum} and {maximum}.")
    return value


@dataclass(frozen=True)
class Settings:
    # Optional integration settings. Standalone Local mode does not require them.
    api_base_url: str
    worker_token: str
    worker_id: str
    poll_interval_seconds: int
    heartbeat_interval_seconds: int

    workspace: Path
    output_directory: Path
    keep_failed_workdirs: bool
    storage_driver: str

    # Optional Backblaze B2 / S3-compatible settings.
    b2_endpoint: str
    b2_region: str
    b2_key_id: str
    b2_application_key: str
    source_bucket: str
    output_bucket: str

    gemini_api_key: str
    gemini_model: str
    whisper_model: str
    whisper_device: str
    whisper_cpu_threads: int
    whisper_num_workers: int
    whisper_beam_size: int
    whisper_vad_filter: bool
    ffmpeg_threads: int
    ffmpeg_preset: str

    output_width: int
    output_height: int
    output_fps: int
    output_crf: int
    min_clip_seconds: int
    max_clip_seconds: int
    target_clip_seconds: int
    max_clips: int
    brand_label: str
    normalize_audio: bool
    audio_filter: str

    ffmpeg: str
    ffprobe: str
    ytdlp: str
    request_timeout_seconds: int

    @classmethod
    def from_env(cls) -> "Settings":
        project_root = Path(__file__).resolve().parents[1]
        config_override = os.getenv("POKUAI_CONFIG_DIR", "").strip()
        if config_override:
            user_config = Path(config_override).expanduser()
        elif os.name == "nt":
            user_config = Path(os.getenv("APPDATA", Path.home())) / "PokuAI"
        elif sys.platform == "darwin":
            user_config = Path.home() / "Library" / "Application Support" / "PokuAI"
        else:
            user_config = Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")) / "pokuai"
        # Load user config first; process environment variables still take precedence.
        for env_file in (user_config / ".env", Path.cwd() / ".env", project_root / ".env"):
            if env_file.is_file():
                load_dotenv(dotenv_path=env_file)

        storage_driver = os.getenv("POKUAI_STORAGE_DRIVER", "local").strip().lower()
        if storage_driver not in {"local", "b2"}:
            raise RuntimeError("POKUAI_STORAGE_DRIVER must be 'local' or 'b2'.")

        whisper_device = os.getenv("POKUAI_WHISPER_DEVICE", "auto").strip().lower()
        if whisper_device not in {"auto", "cpu", "cuda"}:
            raise RuntimeError("POKUAI_WHISPER_DEVICE must be auto, cpu, or cuda.")
        ffmpeg_preset = os.getenv("POKUAI_FFMPEG_PRESET", "veryfast").strip().lower()
        if ffmpeg_preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow"}:
            raise RuntimeError("POKUAI_FFMPEG_PRESET is not a supported x264 preset.")
        available_cpus = os.cpu_count() or 2
        default_threads = min(4, max(1, available_cpus - 1))

        return cls(
            api_base_url=os.getenv("LARAVEL_API_BASE_URL", "").strip().rstrip("/"),
            worker_token=os.getenv("SMARTCUT_WORKER_TOKEN", "").strip(),
            worker_id=os.getenv("SMARTCUT_WORKER_ID", "").strip(),
            poll_interval_seconds=max(2, int(os.getenv("SMARTCUT_POLL_INTERVAL", "8"))),
            heartbeat_interval_seconds=max(10, int(os.getenv("SMARTCUT_HEARTBEAT_INTERVAL", "45"))),
            workspace=Path(os.getenv("SMARTCUT_WORKSPACE", "./work/jobs")).expanduser(),
            output_directory=Path(os.getenv("POKUAI_OUTPUT_DIR", "./outputs")).expanduser(),
            keep_failed_workdirs=_bool_env("SMARTCUT_KEEP_FAILED_WORKDIRS", True),
            storage_driver=storage_driver,
            b2_endpoint=os.getenv("B2_ENDPOINT", "").strip().rstrip("/"),
            b2_region=os.getenv("B2_REGION", "").strip(),
            b2_key_id=os.getenv("B2_KEY_ID", "").strip(),
            b2_application_key=os.getenv("B2_APPLICATION_KEY", "").strip(),
            source_bucket=os.getenv("SMARTCUT_B2_SOURCE_BUCKET", "").strip(),
            output_bucket=os.getenv("SMARTCUT_B2_OUTPUT_BUCKET", "").strip(),
            gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
            gemini_model=os.getenv("SMARTCUT_GEMINI_MODEL", "gemini-3.8-flash"),
            whisper_model=(
                os.getenv("SMARTCUT_WHISPER_MODEL", "").strip()
                or (
                    os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "models", "faster-whisper-small")
                    if os.path.isfile(os.path.join(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), "models", "faster-whisper-small"), "model.bin"))
                    else "small"
                )
            ),
            whisper_device=whisper_device,
            whisper_cpu_threads=_bounded_int_env("POKUAI_WHISPER_CPU_THREADS", default_threads, 1, 64),
            whisper_num_workers=_bounded_int_env("POKUAI_WHISPER_NUM_WORKERS", 1, 1, 8),
            whisper_beam_size=_bounded_int_env("POKUAI_WHISPER_BEAM_SIZE", 3, 1, 10),
            whisper_vad_filter=_bool_env("POKUAI_WHISPER_VAD_FILTER", True),
            ffmpeg_threads=_bounded_int_env("POKUAI_FFMPEG_THREADS", min(2, default_threads), 1, 64),
            ffmpeg_preset=ffmpeg_preset,
            output_width=int(os.getenv("SMARTCUT_OUTPUT_WIDTH", "1080")),
            output_height=int(os.getenv("SMARTCUT_OUTPUT_HEIGHT", "1920")),
            output_fps=int(os.getenv("SMARTCUT_OUTPUT_FPS", "30")),
            output_crf=int(os.getenv("SMARTCUT_OUTPUT_CRF", "20")),
            min_clip_seconds=int(os.getenv("SMARTCUT_MIN_CLIP", "25")),
            max_clip_seconds=int(os.getenv("SMARTCUT_MAX_CLIP", "45")),
            target_clip_seconds=int(os.getenv("SMARTCUT_TARGET_CLIP", "40")),
            max_clips=max(1, min(50, int(os.getenv("SMARTCUT_MAX_CLIPS", "5")))),
            brand_label=os.getenv("SMARTCUT_BRAND_LABEL", "POKUAI"),
            normalize_audio=_bool_env("SMARTCUT_NORMALIZE_AUDIO", True),
            audio_filter=os.getenv("SMARTCUT_AUDIO_FILTER", "loudnorm=I=-16:TP=-1.5:LRA=11"),
            ffmpeg=os.getenv("FFMPEG_BINARY", "ffmpeg"),
            ffprobe=os.getenv("FFPROBE_BINARY", "ffprobe"),
            ytdlp=os.getenv("YTDLP_BINARY", "yt-dlp"),
            request_timeout_seconds=max(10, int(os.getenv("SMARTCUT_REQUEST_TIMEOUT", "45"))),
        )
