from __future__ import annotations

import logging
import re
from typing import Any

import requests


log = logging.getLogger(__name__)


class JobCancelled(Exception):
    """Raised when the Laravel user cancelled a running job."""


class WorkerLeaseLost(Exception):
    """Raised when this worker no longer owns the job lease."""


class LaravelClient:
    def __init__(self, api_base_url: str, token: str, worker_id: str, timeout: int = 45):
        self.base_url = api_base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {token}",
            "X-SmartCut-Worker-ID": worker_id,
            "Accept": "application/json",
            "User-Agent": "PokuPost-SmartCut-Worker/0.1",
        })

    def _post(self, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        response = self.session.post(
            f"{self.base_url}{path}",
            json=payload or {},
            timeout=self.timeout,
        )
        try:
            body = response.json() if response.content else {}
        except ValueError:
            body = {"message": response.text[:1000]}

        if response.status_code == 409 and body.get("cancelled"):
            raise JobCancelled("Job was cancelled by the user.")
        if response.status_code in (401, 403, 404):
            raise WorkerLeaseLost(f"Worker authentication/lease rejected: HTTP {response.status_code}")
        if not response.ok:
            message = body.get("message") or response.text[:1000]
            raise RuntimeError(f"Laravel API {response.status_code}: {message}")
        return body

    def claim(self) -> dict[str, Any] | None:
        body = self._post("/internal/smart-autocut/claim")
        return body.get("job")

    def heartbeat(self, job_uuid: str) -> bool:
        body = self._post(f"/internal/smart-autocut/jobs/{job_uuid}/heartbeat")
        return bool(body.get("cancelled", False))

    def progress(self, job_uuid: str, progress: int, stage: str) -> None:
        body = self._post(
            f"/internal/smart-autocut/jobs/{job_uuid}/progress",
            {"progress": int(progress), "stage": stage},
        )
        if body.get("cancelled"):
            raise JobCancelled("Job was cancelled by the user.")

    def complete(self, job_uuid: str, clips: list[dict[str, Any]]) -> dict[str, Any]:
        return self._post(
            f"/internal/smart-autocut/jobs/{job_uuid}/complete",
            {"clips": clips},
        )

    def fail(self, job_uuid: str, error_code: str, error_message: str) -> dict[str, Any]:
        safe_code = re.sub(r"[^A-Z0-9_]", "_", error_code.upper())[:80] or "PROCESSING_FAILED"
        return self._post(
            f"/internal/smart-autocut/jobs/{job_uuid}/fail",
            {
                "error_code": safe_code,
                "error_message": error_message[:2000],
            },
        )
