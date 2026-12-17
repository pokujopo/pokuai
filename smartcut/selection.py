from __future__ import annotations

import json
import logging
import math
import os
from typing import Any

from .config import Settings

log = logging.getLogger(__name__)

HOOK_PHRASES = {
    "kwa nini": 4,
    "jinsi ya": 4,
    "siri": 3,
    "tatizo": 2,
    "kosa kubwa": 4,
    "why": 2,
    "how to": 4,
}


def hook_score(text: str) -> float:
    lowered = text.lower()
    return sum(weight for phrase, weight in HOOK_PHRASES.items() if phrase in lowered) + (2 if "?" in text else 0)


def create_local_candidates(rows: list[dict], duration: float, settings: Settings) -> list[dict]:
    candidates = []
    for row in rows:
        start = max(0.0, row["start"] - 1.0)
        if duration - start < settings.min_clip_seconds:
            continue
        end = min(duration, start + settings.target_clip_seconds)
        window = [r for r in rows if r["end"] > start and r["start"] < end]
        if not window:
            continue
        full_text = " ".join(r["text"] for r in window)
        opening_text = " ".join(r["text"] for r in window if r["start"] < start + 8)
        score = hook_score(opening_text) * 5 + hook_score(full_text) * 0.35
        candidates.append({
            "start_seconds": start,
            "end_seconds": end,
            "score": min(100, score),
            "title": " ".join(opening_text.split()[:6]) or "Highlight",
            "reason": "Local heuristic hook scoring",
            "source": "local",
        })
    return candidates


def choose_with_gemini(rows: list[dict], duration: float, settings: Settings) -> list[dict]:
    if not settings.gemini_api_key:
        log.warning("GEMINI_API_KEY is not set; using local highlight fallback only.")
        return []

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key)
    except Exception:
        log.exception("Unable to initialize Gemini client; using local fallback.")
        return []

    block_size = 8 * 60
    blocks: dict[int, list[dict]] = {}
    for row in rows:
        blocks.setdefault(int(row["start"] // block_size), []).append(row)

    candidates = []
    for _block_id, block_rows in sorted(blocks.items()):
        transcript = "\n".join(
            f'[{row["start"]:.2f} - {row["end"]:.2f}] {row["text"]}'
            for row in block_rows
        )
        prompt = f"""Select up to 3 viral moments from this transcript (between {settings.min_clip_seconds} and {settings.max_clip_seconds} secs).
Return JSON structure ONLY:
{{
  "clips": [ {{"start_seconds": 15.0, "end_seconds": 45.0, "title": "Hook", "reason": "Viral reason", "score": 90}} ]
}}
Transcript:
{transcript}"""
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            payload = json.loads(response.text or "{}")
            for item in payload.get("clips", []):
                if "start_seconds" not in item or "end_seconds" not in item:
                    continue
                candidates.append({
                    "start_seconds": float(item["start_seconds"]),
                    "end_seconds": float(item["end_seconds"]),
                    "score": float(item.get("score", 70.0)),
                    "title": str(item.get("title", "Highlight")),
                    "reason": str(item.get("reason", "Gemini selected highlight")),
                    "source": "gemini",
                })
        except Exception:
            log.exception("Gemini selection failed for transcript block %s.", _block_id)
    return candidates


def overlaps_existing(candidate: dict, selected: list[dict], threshold: float = 8) -> bool:
    for existing in selected:
        overlap = max(
            0.0,
            min(candidate["end_seconds"], existing["end_seconds"])
            - max(candidate["start_seconds"], existing["start_seconds"]),
        )
        if overlap > threshold:
            return True
    return False


def sanitize_candidates(
    candidates: list[dict],
    duration: float,
    settings: Settings,
) -> list[dict]:
    """Reject unsafe Gemini timestamps and clip lengths before FFmpeg rendering."""
    safe = []
    for candidate in candidates:
        try:
            raw_start = float(candidate["start_seconds"])
            raw_end = float(candidate["end_seconds"])
            if raw_start < 0 or raw_end > duration:
                continue
            start = raw_start
            end = raw_end
        except (KeyError, TypeError, ValueError):
            continue

        clip_duration = end - start
        if clip_duration < settings.min_clip_seconds or clip_duration > settings.max_clip_seconds:
            continue
        if start >= duration or end > duration or end <= start:
            continue
        candidate = dict(candidate)
        candidate["start_seconds"] = start
        candidate["end_seconds"] = end
        candidate["score"] = max(0.0, min(100.0, float(candidate.get("score", 0))))
        safe.append(candidate)
    return safe


def select_highlights(rows: list[dict], duration: float, settings: Settings) -> list[dict]:
    gemini = sanitize_candidates(
        choose_with_gemini(rows, duration, settings), duration, settings
    )
    local = sanitize_candidates(
        create_local_candidates(rows, duration, settings), duration, settings
    )

    selected = sorted(gemini, key=lambda item: item["score"], reverse=True)[:settings.max_clips]
    for candidate in sorted(local, key=lambda item: item["score"], reverse=True):
        if len(selected) >= settings.max_clips:
            break
        if not overlaps_existing(candidate, selected):
            selected.append(candidate)

    # Keep score for ranking, but return clips in the same order as the source video.
    return sorted(selected, key=lambda item: item["start_seconds"])



def resolve_editing_settings(raw: dict | None) -> dict:
    """Validate clip duration and caption appearance preferences."""
    if raw is None:
        raw = {}

    if not isinstance(raw, dict):
        raise ValueError("SmartCut editing_settings must be an object.")

    duration = raw.get("clip_duration_seconds")
    if duration is None:
        duration = 120

    if (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or not 15 <= duration <= 600
    ):
        raise ValueError("Clip duration must be between 15 and 600 seconds.")

    template = raw.get("caption_template", "bold_highlight")
    if template not in {"classic", "bold_highlight", "clean", "boxed"}:
        raise ValueError("Unsupported caption template.")

    position = raw.get("caption_position", "bottom")
    if position not in {"top", "center", "bottom"}:
        raise ValueError("Unsupported caption position.")

    size = raw.get("caption_size", "medium")
    if size not in {"small", "medium", "large"}:
        raise ValueError("Unsupported caption size.")

    captions_enabled = raw.get("captions_enabled", True)
    if not isinstance(captions_enabled, bool):
        raise ValueError("captions_enabled must be boolean.")

    def validate_color(name: str, value: object, default: str) -> str:
        if value is None:
            value = default
        if (
            not isinstance(value, str)
            or len(value) != 7
            or value[0] != "#"
            or any(char not in "0123456789abcdefABCDEF" for char in value[1:])
        ):
            raise ValueError(f"{name} must be a six-digit hexadecimal color.")
        return value.upper()

    return {
        "clip_duration_seconds": duration,
        "captions_enabled": captions_enabled,
        "caption_template": template,
        "caption_position": position,
        "caption_size": size,
        "text_color": validate_color(
            "text_color", raw.get("text_color"), "#FFFFFF"
        ),
        "highlight_color": validate_color(
            "highlight_color", raw.get("highlight_color"), "#F59E0B"
        ),
    }

def create_fixed_duration_candidates(
    duration: float,
    clip_duration_seconds: int,
    max_clips: int = 50,
) -> list[dict]:
    """Split a video into consecutive clips without requiring speech."""
    duration = float(duration)

    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Source video duration must be greater than zero.")

    if (
        isinstance(clip_duration_seconds, bool)
        or not isinstance(clip_duration_seconds, int)
        or not 15 <= clip_duration_seconds <= 600
    ):
        raise ValueError("Clip duration must be between 15 and 600 seconds.")

    if isinstance(max_clips, bool) or not isinstance(max_clips, int) or max_clips < 1:
        raise ValueError("max_clips must be a positive integer.")

    requested_clip_count = math.ceil(duration / clip_duration_seconds)
    clip_count = min(requested_clip_count, max_clips)

    if requested_clip_count > max_clips and clip_count > 1:
        # Distribute the permitted clips across the complete source instead of
        # silently producing an arbitrary number or returning only its beginning.
        last_start = max(0.0, duration - clip_duration_seconds)
        starts = [last_start * index / (clip_count - 1) for index in range(clip_count)]
    else:
        starts = [index * clip_duration_seconds for index in range(clip_count)]

    candidates = []
    for index, start in enumerate(starts):
        end = min(duration, start + clip_duration_seconds)

        candidates.append({
            "start_seconds": round(start, 3),
            "end_seconds": round(end, 3),
            "score": 0.0,
            "title": f"Clip {index + 1:03d}",
            "reason": "Fixed-duration video segment",
            "source": "fixed_duration",
        })

    # Avoid producing an unnecessarily tiny final clip.
    if len(candidates) > 1:
        final_duration = (
            candidates[-1]["end_seconds"]
            - candidates[-1]["start_seconds"]
        )

        if final_duration < 15:
            candidates[-2]["end_seconds"] = round(duration, 3)
            candidates.pop()

    return candidates


def generate_clip_metadata(
    clips: list[dict],
    rows: list[dict],
    settings: Settings,
    caption_settings: dict | None = None,
    detected_language: str | None = None,
) -> list[dict]:
    """
    Generate per-clip titles, descriptions, hashtags and short SVG subtitles.
    Transcript is the source of truth; names and facts must never be invented.
    """
    import re
    import time

    options = caption_settings or {}
    language_preference = str(options.get("language", "auto"))
    language = (
        language_preference
        if language_preference != "auto"
        else (detected_language or "same language as the transcript")
    )

    length = str(options.get("length", "long"))
    description_limits = {
        "short": 260,
        "medium": 500,
        "long": 850,
    }
    max_description = description_limits.get(length, 850)

    include_emojis = bool(options.get("include_emojis", True))
    include_hashtags = bool(options.get("include_hashtags", True))
    generate_social_caption = bool(
        options.get("generate_social_caption", True)
    )
    platform = str(options.get("platform", "general"))
    tone = str(options.get("tone", "engaging"))

    def clip_transcript(clip: dict) -> str:
        start = float(clip["start_seconds"])
        end = float(clip["end_seconds"])

        selected_rows = [
            row for row in rows
            if float(row.get("end", 0)) > start
            and float(row.get("start", 0)) < end
        ]

        text = " ".join(
            str(row.get("text", "")).strip()
            for row in selected_rows
            if str(row.get("text", "")).strip()
        )
        return " ".join(text.split())[:9000]

    def fallback_title(clip: dict, transcript: str) -> str:
        current = str(clip.get("title") or "").strip()
        generic = re.fullmatch(
            r"(clip\s*\d+|highlight|smartcut highlight|featured moment)",
            current,
            flags=re.IGNORECASE,
        )

        if current and not generic:
            return current[:75]

        if transcript:
            first_sentence = re.split(r"(?<=[.!?])\s+", transcript, maxsplit=1)[0]
            words = first_sentence.split()[:10]
            return " ".join(words)[:75].strip(" .,!?:;") or "Video highlight"

        return current[:75] if current else "Video highlight"

    def clean_text(value: object, limit: int) -> str:
        text = " ".join(str(value or "").split())
        return text[:limit].rsplit(" ", 1)[0] if len(text) > limit else text

    def normalize_hashtags(value: object) -> list[str]:
        if not include_hashtags:
            return []

        if isinstance(value, str):
            values = value.split()
        elif isinstance(value, list):
            values = value
        else:
            values = []

        tags = []
        for item in values:
            tag = str(item).strip()
            if not tag:
                continue
            tag = tag.replace(" ", "")
            if not tag.startswith("#"):
                tag = "#" + tag.lstrip("#")
            if len(tag) > 45 or len(tag) < 2:
                continue
            if tag not in tags:
                tags.append(tag)
            if len(tags) >= 7:
                break

        return tags

    contexts = []
    output = []

    for index, clip in enumerate(clips, start=1):
        transcript = clip_transcript(clip)
        fallback = fallback_title(clip, transcript)

        # Never present raw Whisper transcription as an AI-written
        # social description when Gemini metadata is unavailable.
        description = ""
        overlay_subtitle = ""

        output_clip = dict(clip)
        output_clip.update({
            "title": fallback,
            "description": description,
            "overlay_subtitle": overlay_subtitle,
            "hashtags": [],
            "social_caption": "",
            "metadata_source": "transcript_fallback",
            "metadata_status": "needs_review",
        })
        output.append(output_clip)

        if transcript:
            contexts.append({
                "clip_index": index,
                "start_seconds": round(float(clip["start_seconds"]), 2),
                "end_seconds": round(float(clip["end_seconds"]), 2),
                "selection_title": str(clip.get("title") or ""),
                "transcript": transcript,
            })

    if not contexts:
        log.warning(
            "No clip transcripts available for AI metadata. "
            "Using safe fallback titles without invented descriptions."
        )
        return output

    if not settings.gemini_api_key:
        log.warning(
            "GEMINI_API_KEY is missing; clip metadata uses transcript fallback."
        )
        return output

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key)
    except Exception:
        log.exception(
            "Unable to initialize Gemini for clip metadata; using fallback."
        )
        return output

    # Generate metadata in small batches to keep prompts manageable.
    for batch_start in range(0, len(contexts), 4):
        batch = contexts[batch_start:batch_start + 4]

        prompt = f"""
You are PokuPost's professional short-form video editor and social copywriter.

Create metadata for EACH supplied clip using ONLY its transcript.

LANGUAGE: {language}
PLATFORM: {platform}
TONE: {tone}
DESCRIPTION LENGTH: {length}, maximum {max_description} characters.
EMOJIS IN DESCRIPTION: {"Allowed where natural" if include_emojis else "Do not use emojis"}
HASHTAGS: {"Generate 4 to 7 relevant hashtags" if include_hashtags else "Return an empty hashtags array"}

Return valid JSON only, with this exact structure:
{{
  "clips": [
    {{
      "clip_index": 1,
      "title": "A compelling and accurate headline",
      "overlay_subtitle": "A short phrase suitable for a video lower-third",
      "description": "A useful social media description of this exact clip.",
      "hashtags": ["#RelevantTopic", "#PokuPost"]
    }}
  ]
}}

RULES:
- The title must describe the actual point made in the clip.
- Make the title engaging, clear and specific, normally 35-75 characters.
- The overlay_subtitle must be concise and fit in a video lower-third, maximum 88 characters.
- The description must explain the clip accurately, not merely repeat its title.
- Hashtags must relate to the transcript, language and topic.
- Never invent a guest name, person, organization, statistic, event or quotation.
- Do not claim a person is a guest unless the transcript establishes it.
- Do not use generic titles such as "Amazing video" or "Watch this".
- Do not add facts from outside the transcript.
- Return one result for every supplied clip, retaining its exact clip_index.
- Do not include timestamps or explanations outside the JSON.

CLIPS:
{json.dumps(batch, ensure_ascii=False)}
"""

        try:
            fallback_model = os.getenv(
                "SMARTCUT_GEMINI_METADATA_FALLBACK_MODEL",
                "gemini-3.5-flash-lite",
            ).strip()

            model_candidates = [settings.gemini_model]
            if fallback_model and fallback_model not in model_candidates:
                model_candidates.append(fallback_model)

            response = None
            model_used = None
            last_model_error = None

            transient_status_codes = {408, 429, 500, 502, 503, 504}
            retry_delays = (2, 5, 15)

            for model_name in model_candidates:
                for attempt in range(len(retry_delays) + 1):
                    if attempt > 0:
                        delay = retry_delays[attempt - 1]
                        log.warning(
                            "Retrying Gemini metadata model %s in %ss "
                            "(attempt %s/%s).",
                            model_name,
                            delay,
                            attempt + 1,
                            len(retry_delays) + 1,
                        )
                        time.sleep(delay)

                    try:
                        candidate_response = client.models.generate_content(
                            model=model_name,
                            contents=prompt,
                            config=types.GenerateContentConfig(
                                response_mime_type="application/json",
                                temperature=0.35,
                            ),
                        )

                        if not candidate_response or not candidate_response.text:
                            raise ValueError(
                                f"Gemini model {model_name} returned an empty response."
                            )

                        response = candidate_response
                        model_used = model_name
                        break

                    except Exception as model_error:
                        last_model_error = model_error
                        status_code = (
                            getattr(model_error, "code", None)
                            or getattr(model_error, "status_code", None)
                        )

                        try:
                            status_code = int(status_code)
                        except (TypeError, ValueError):
                            match = re.search(
                                r"\\b(408|429|500|502|503|504)\\b",
                                str(model_error),
                            )
                            status_code = int(match.group(1)) if match else None

                        log.warning(
                            "Gemini metadata model %s failed (HTTP %s, attempt %s/%s).",
                            model_name,
                            status_code or "unknown",
                            attempt + 1,
                            len(retry_delays) + 1,
                        )

                        if status_code not in transient_status_codes:
                            raise

                        # Exhausted retries for this model; try the next model.
                        if attempt == len(retry_delays):
                            break

                if response is not None:
                    break

            if response is None:
                raise RuntimeError(
                    "All configured Gemini metadata models are unavailable."
                ) from last_model_error


            payload = json.loads(response.text or "{}")
            generated = payload.get("clips", [])

            if not isinstance(generated, list):
                raise ValueError("Gemini metadata response has no clips array.")

            for item in generated:
                if not isinstance(item, dict):
                    continue

                try:
                    clip_index = int(item.get("clip_index", 0))
                except (TypeError, ValueError):
                    continue

                if not 1 <= clip_index <= len(output):
                    continue

                target = output[clip_index - 1]

                title = clean_text(item.get("title"), 75)
                description = clean_text(
                    item.get("description"), max_description
                )
                overlay_subtitle = clean_text(
                    item.get("overlay_subtitle"), 88
                )
                hashtags = normalize_hashtags(item.get("hashtags"))

                if title:
                    target["title"] = title
                if description:
                    target["description"] = description
                if overlay_subtitle:
                    target["overlay_subtitle"] = overlay_subtitle
                elif description:
                    target["overlay_subtitle"] = clean_text(description, 88)

                target["hashtags"] = hashtags
                target["social_caption"] = (
                    "\n\n".join(
                        part for part in [
                            target["description"],
                            " ".join(hashtags) if hashtags else "",
                        ]
                        if part
                    )
                    if generate_social_caption else ""
                )
                target["metadata_source"] = "gemini"
                target["metadata_model"] = model_used
                target["metadata_status"] = (
                    "ready_for_review" if title and description else "needs_review"
                )

            log.info(
                "Gemini generated metadata for clip batch %s-%s.",
                batch_start + 1,
                batch_start + len(batch),
            )

        except Exception:
            log.exception(
                "Gemini clip metadata generation failed for batch starting at %s.",
                batch_start + 1,
            )

    # Ensure social captions are composed consistently for generated results.
    for clip in output:
        if clip.get("metadata_source") == "gemini":
            if generate_social_caption and not clip.get("social_caption"):
                parts = [
                    clip.get("description", ""),
                    " ".join(clip.get("hashtags", [])),
                ]
                clip["social_caption"] = "\n\n".join(
                    part for part in parts if part
                )

    return output
