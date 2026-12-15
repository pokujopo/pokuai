from __future__ import annotations

import logging
import shutil
from pathlib import Path
from urllib.parse import quote, urlsplit

from .config import Settings

log = logging.getLogger(__name__)


class LocalStorage:
    """Local filesystem storage used by PokuAI Standalone by default."""

    driver = "local"

    def __init__(self, settings: Settings):
        self.settings = settings
        self.root = settings.output_directory.expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def upload_clip(self, local_path: Path, job_uuid: str, clip_id: str) -> dict:
        if not local_path.is_file() or local_path.stat().st_size <= 0:
            raise RuntimeError(f"Rendered clip is missing or empty: {local_path}")

        destination = self.root / job_uuid / f"{clip_id}.mp4"
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(local_path, destination)
        return {
            "object_key": str(destination.relative_to(self.root)),
            "video_url": str(destination),
            "local_path": str(destination),
            "size_bytes": destination.stat().st_size,
        }

    def verify_public_video(self, video_path: str) -> None:
        path = Path(video_path).expanduser()
        if not path.is_file() or path.stat().st_size <= 0:
            raise RuntimeError(f"Local output verification failed: {path}")


class B2Storage:
    """Optional B2 S3-compatible storage adapter."""

    driver = "b2"

    def __init__(self, settings: Settings):
        self.settings = settings
        missing = [
            name for name, value in (
                ("B2_ENDPOINT", settings.b2_endpoint),
                ("B2_REGION", settings.b2_region),
                ("B2_KEY_ID", settings.b2_key_id),
                ("B2_APPLICATION_KEY", settings.b2_application_key),
                ("SMARTCUT_B2_SOURCE_BUCKET", settings.source_bucket),
                ("SMARTCUT_B2_OUTPUT_BUCKET", settings.output_bucket),
            ) if not value
        ]
        if missing:
            raise RuntimeError("B2 storage selected but settings are missing: " + ", ".join(missing))

        try:
            import boto3
            from botocore.config import Config
        except ImportError as exc:
            raise RuntimeError(
                "B2 is optional. Install it with: pip install -r requirements-b2.txt"
            ) from exc

        self.client = boto3.client(
            "s3",
            endpoint_url=settings.b2_endpoint,
            region_name=settings.b2_region,
            aws_access_key_id=settings.b2_key_id,
            aws_secret_access_key=settings.b2_application_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=20,
                read_timeout=60,
                retries={"max_attempts": 3, "mode": "standard"},
            ),
        )
        self.client.meta.events.register("before-send.s3", self._remove_expect_header)

    @staticmethod
    def _remove_expect_header(request, **kwargs):
        request.headers.pop("Expect", None)

    def download_source(self, bucket: str, key: str, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        log.info("Downloading private source object from B2: bucket=%s key=%s", bucket, key)
        self.client.download_file(bucket, key, str(destination))
        if not destination.exists() or destination.stat().st_size <= 0:
            raise RuntimeError("Source video download returned an empty file.")
        return destination

    def upload_clip(self, local_path: Path, job_uuid: str, clip_id: str) -> dict:
        object_key = f"clips/{job_uuid}/{clip_id}.mp4"
        self.client.upload_file(
            str(local_path), self.settings.output_bucket, object_key,
            ExtraArgs={"ContentType": "video/mp4"},
        )
        head = self.client.head_object(Bucket=self.settings.output_bucket, Key=object_key)
        public_url = self.public_url(object_key)
        return {
            "object_key": object_key,
            "video_url": public_url,
            "size_bytes": int(head["ContentLength"]),
        }

    def public_url(self, object_key: str) -> str:
        endpoint_host = urlsplit(self.settings.b2_endpoint).netloc.lower()
        return f"https://{self.settings.output_bucket}.{endpoint_host}/{quote(object_key, safe='/')}"

    def verify_public_video(self, public_url: str) -> None:
        import requests
        response = requests.get(
            public_url, headers={"Range": "bytes=0-1023"}, stream=True, timeout=30,
        )
        try:
            content_type = response.headers.get("Content-Type", "").lower()
            if response.status_code not in (200, 206) or "video/mp4" not in content_type:
                raise RuntimeError(
                    f"Rendered clip is not publicly readable as video/mp4 (HTTP {response.status_code})."
                )
        finally:
            response.close()
