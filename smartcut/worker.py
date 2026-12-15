from __future__ import annotations

import logging
import os
import platform
import signal
import threading
import time
import traceback
from uuid import uuid4

from .config import Settings
from .laravel_client import JobCancelled, LaravelClient, WorkerLeaseLost
from .pipeline import SmartCutPipeline
from .storage import B2Storage
from .transcription import WhisperTranscriber

log = logging.getLogger(__name__)


class HeartbeatMonitor:
    def __init__(self, client: LaravelClient, job_uuid: str, interval: int):
        self.client = client
        self.job_uuid = job_uuid
        self.interval = interval
        self.cancelled = threading.Event()
        self.lease_lost = threading.Event()
        self.stop_event = threading.Event()
        self.thread = threading.Thread(
            target=self._run,
            name=f"smartcut-heartbeat-{job_uuid[:8]}",
            daemon=True,
        )

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread.is_alive():
            self.thread.join(timeout=5)

    def check(self) -> None:
        if self.cancelled.is_set():
            raise JobCancelled("Job cancelled by the user.")
        if self.lease_lost.is_set():
            raise WorkerLeaseLost("Worker lease was lost; stopping this job.")

    def _run(self) -> None:
        consecutive_errors = 0
        while not self.stop_event.wait(self.interval):
            try:
                cancelled = self.client.heartbeat(self.job_uuid)
                consecutive_errors = 0
                if cancelled:
                    log.info("Job %s was cancelled by its owner.", self.job_uuid)
                    self.cancelled.set()
                    return
            except JobCancelled:
                self.cancelled.set()
                return
            except WorkerLeaseLost:
                log.error("Worker lease for job %s is no longer valid.", self.job_uuid)
                self.lease_lost.set()
                return
            except Exception:
                consecutive_errors += 1
                log.exception("Heartbeat failed for job %s (%s consecutive errors).", self.job_uuid, consecutive_errors)
                if consecutive_errors >= 3:
                    self.lease_lost.set()
                    return


class SmartCutWorker:
    def __init__(self, settings: Settings):
        self.settings = settings
        worker_id = settings.worker_id or f"{platform.node()}-{os.getpid()}-{uuid4().hex[:8]}"
        self.worker_id = worker_id
        self.client = LaravelClient(
            settings.api_base_url,
            settings.worker_token,
            worker_id,
            timeout=settings.request_timeout_seconds,
        )
        self.storage = B2Storage(settings)
        self.transcriber = WhisperTranscriber(settings)
        self.pipeline = SmartCutPipeline(settings, self.storage, self.transcriber)
        self.shutdown = threading.Event()

    def run_forever(self) -> None:
        log.info("SmartCut worker started. worker_id=%s api=%s", self.worker_id, self.settings.api_base_url)
        idle_polls = 0
        while not self.shutdown.is_set():
            try:
                job = self.client.claim()
                if not job:
                    idle_polls += 1
                    if idle_polls == 1 or idle_polls % 60 == 0:
                        log.info(
                            "No queued SmartCut jobs. idle_polls=%s next_poll_in=%ss",
                            idle_polls,
                            self.settings.poll_interval_seconds,
                        )
                    self.shutdown.wait(self.settings.poll_interval_seconds)
                    continue

                idle_polls = 0
                self.process_job(job)
            except WorkerLeaseLost:
                log.exception("Worker authentication/claim was rejected. Stopping worker.")
                raise
            except Exception:
                log.exception("Worker polling cycle failed.")
                self.shutdown.wait(self.settings.poll_interval_seconds)
        log.info("SmartCut worker stopped.")

    def process_job(self, job: dict) -> None:
        job_uuid = job["uuid"]
        log.info("Claimed SmartCut job %s source=%s", job_uuid, (job.get("source") or {}).get("type"))
        monitor = HeartbeatMonitor(
            self.client,
            job_uuid,
            self.settings.heartbeat_interval_seconds,
        )
        monitor.start()

        def check_cancelled() -> None:
            monitor.check()

        def progress(value: int, stage: str) -> None:
            monitor.check()
            self.client.progress(job_uuid, value, stage)

        try:
            clips = self.pipeline.process(job, progress, check_cancelled)
            monitor.check()
            monitor.stop()
            response = self.client.complete(job_uuid, clips)
            log.info(
                "Job %s completed. imported_clips=%s",
                job_uuid,
                (response.get("result") or {}).get("clips_imported", len(clips)),
            )
            self._cleanup(job_uuid, success=True)
        except JobCancelled:
            log.info("Job %s stopped because the user cancelled it.", job_uuid)
            self._cleanup(job_uuid, success=False)
        except WorkerLeaseLost:
            log.error("Job %s stopped because the worker lease was lost.", job_uuid)
            self._cleanup(job_uuid, success=False)
        except Exception as exc:
            log.exception("SmartCut job %s failed.", job_uuid)
            monitor.stop()
            if not monitor.lease_lost.is_set() and not monitor.cancelled.is_set():
                try:
                    self.client.fail(
                        job_uuid,
                        "PROCESSING_FAILED",
                        str(exc) or traceback.format_exc()[-1500:],
                    )
                except Exception:
                    log.exception("Could not report failure for SmartCut job %s.", job_uuid)
            self._cleanup(job_uuid, success=False)
        finally:
            monitor.stop()

    def _cleanup(self, job_uuid: str, success: bool) -> None:
        if not success and self.settings.keep_failed_workdirs:
            log.info("Keeping failed SmartCut workspace for diagnosis: %s", job_uuid)
            return
        import shutil

        workspace = self.settings.workspace / job_uuid
        try:
            shutil.rmtree(workspace, ignore_errors=True)
        except Exception:
            log.exception("Could not clean workspace for job %s.", job_uuid)

    def stop(self, *_args) -> None:
        log.info("Shutdown signal received.")
        self.shutdown.set()


def main() -> None:
    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO").upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = Settings.from_env()
    worker = SmartCutWorker(settings)
    signal.signal(signal.SIGINT, worker.stop)
    signal.signal(signal.SIGTERM, worker.stop)
    worker.run_forever()


if __name__ == "__main__":
    main()
