from types import SimpleNamespace

from smartcut.selection import (
    create_fixed_duration_candidates,
    select_highlights,
)
from smartcut.transcription import approximate_segment_word_timestamps


def test_fixed_duration_fallback_respects_limit_and_spreads_across_source():
    clips = create_fixed_duration_candidates(
        duration=600.0,
        clip_duration_seconds=30,
        max_clips=5,
    )
    assert len(clips) == 5
    assert clips[0]["start_seconds"] == 0.0
    assert clips[-1]["end_seconds"] == 600.0
    assert all(
        29.9 <= clip["end_seconds"] - clip["start_seconds"] <= 30.1
        for clip in clips
    )
    assert [clip["start_seconds"] for clip in clips] == sorted(
        clip["start_seconds"] for clip in clips
    )


def test_fixed_duration_fallback_keeps_natural_count_below_limit():
    clips = create_fixed_duration_candidates(
        duration=191.67,
        clip_duration_seconds=120,
        max_clips=5,
    )
    assert len(clips) == 2
    assert clips[0]["start_seconds"] == 0.0
    assert clips[-1]["end_seconds"] == 191.67


def test_highlights_are_returned_in_source_video_order(monkeypatch):
    import smartcut.selection as selection

    candidates = [
        {"start_seconds": 80.0, "end_seconds": 110.0, "score": 95, "title": "Later"},
        {"start_seconds": 10.0, "end_seconds": 40.0, "score": 80, "title": "Earlier"},
    ]
    monkeypatch.setattr(selection, "choose_with_gemini", lambda *_: candidates)
    monkeypatch.setattr(selection, "create_local_candidates", lambda *_: [])
    settings = SimpleNamespace(
        gemini_api_key="test-key",
        min_clip_seconds=15,
        max_clip_seconds=120,
        max_clips=5,
    )
    selected = select_highlights([], 180.0, settings)
    assert [item["start_seconds"] for item in selected] == [10.0, 80.0]


def test_segment_transcript_gets_approximate_word_timestamps():
    words = approximate_segment_word_timestamps("Hello there PokuAI", 4.0, 7.0)
    assert [word["text"] for word in words] == ["Hello", "there", "PokuAI"]
    assert words[0]["start"] == 4.0
    assert words[-1]["end"] == 7.0
    assert all(word["end"] > word["start"] for word in words)
