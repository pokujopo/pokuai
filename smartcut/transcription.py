from __future__ import annotations

import logging
import re
from pathlib import Path

from .config import Settings

log = logging.getLogger(__name__)


def approximate_segment_word_timestamps(
    text: str,
    start: float,
    end: float,
) -> list[dict]:
    """Approximate per-word times when a Whisper segment has text but no word data."""
    tokens = re.findall(r"\S+", str(text or "").strip())
    start = float(start)
    end = float(end)
    if not tokens or end <= start:
        return []

    span = end - start
    count = len(tokens)
    timed_words = []
    for index, token in enumerate(tokens):
        word_start = start + span * index / count
        word_end = start + span * (index + 1) / count
        if word_end > word_start:
            timed_words.append({
                "start": word_start,
                "end": word_end,
                "text": token,
            })
    return timed_words


class WhisperTranscriber:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.model = None
        self.device = None
        self.compute_type = None
        self.detected_language = None
        self.language_probability = 0.0

    def _preferred_device(self) -> str:
        requested = self.settings.whisper_device
        if requested == "cpu":
            return "cpu"
        if requested == "cuda":
            return "cuda"
        try:
            import ctranslate2
            return "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception as exc:
            log.info("CUDA availability check failed; using CPU: %s", exc)
            return "cpu"

    def _create_model(self, device: str):
        from faster_whisper import WhisperModel

        compute_type = "float16" if device == "cuda" else "int8"
        log.info(
            "Loading Whisper model=%s device=%s compute_type=%s cpu_threads=%s workers=%s.",
            self.settings.whisper_model, device, compute_type,
            self.settings.whisper_cpu_threads, self.settings.whisper_num_workers,
        )
        model = WhisperModel(
            self.settings.whisper_model,
            device=device,
            compute_type=compute_type,
            cpu_threads=self.settings.whisper_cpu_threads,
            num_workers=self.settings.whisper_num_workers,
        )
        self.device = device
        self.compute_type = compute_type
        return model

    def _load(self) -> None:
        if self.model is not None:
            return

        preferred = self._preferred_device()
        try:
            self.model = self._create_model(preferred)
        except Exception as exc:
            if preferred != "cuda":
                raise
            log.warning("Whisper CUDA initialization failed; falling back to CPU int8: %s", exc)
            self.model = self._create_model("cpu")

    def _transcribe_once(self, source: Path):
        segments_gen, info = self.model.transcribe(
            str(source),
            beam_size=self.settings.whisper_beam_size,
            vad_filter=self.settings.whisper_vad_filter,
            word_timestamps=True,
        )
        return list(segments_gen), info

    def transcribe(self, source: Path) -> tuple[list[dict], list[dict]]:
        self._load()
        try:
            segments, info = self._transcribe_once(source)
        except Exception:
            if self.device != "cuda":
                raise
            log.exception("Whisper CUDA transcription failed; retrying with CPU int8.")
            self.model = self._create_model("cpu")
            segments, info = self._transcribe_once(source)

        self.detected_language = getattr(info, "language", None)
        self.language_probability = float(getattr(info, "language_probability", 0.0) or 0.0)

        rows = [
            {"start": float(segment.start), "end": float(segment.end), "text": segment.text.strip()}
            for segment in segments
            if segment.text and segment.text.strip()
        ]
        words: list[dict] = []
        fallback_segments = 0
        for segment in segments:
            segment_words = []
            for word in (segment.words or []):
                if word.word.strip() and word.end > word.start:
                    segment_words.append({
                        "start": float(word.start),
                        "end": float(word.end),
                        "text": word.word.strip(),
                    })

            if not segment_words:
                segment_words = approximate_segment_word_timestamps(
                    segment.text,
                    segment.start,
                    segment.end,
                )
                if segment_words:
                    fallback_segments += 1

            words.extend(segment_words)

        words.sort(key=lambda item: item["start"])
        if fallback_segments:
            log.warning(
                "Whisper returned segment text without word timestamps; "
                "used approximate word timings for %s segment(s).",
                fallback_segments,
            )
        log.info(
            "Whisper transcription produced %s text segment(s) and %s timed word(s).",
            len(rows),
            len(words),
        )
        if not rows:
            log.info(
                "No speech detected (language=%s, probability=%.2f). "
                "Pipeline will use duration-based splitting.",
                self.detected_language, self.language_probability,
            )
            return [], []
        return rows, words
