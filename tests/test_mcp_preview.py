from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import smartcut.mcp_preview as preview
from smartcut.mcp_preview import parse_byte_range


def test_full_video_request_returns_entire_file():
    assert parse_byte_range(None, 100) == (200, 0, 99)


def test_single_byte_range_returns_partial_content():
    assert parse_byte_range("bytes=10-19", 100) == (206, 10, 19)


def test_open_ended_byte_range():
    assert parse_byte_range("bytes=90-", 100) == (206, 90, 99)


def test_suffix_byte_range():
    assert parse_byte_range("bytes=-10", 100) == (206, 90, 99)


def test_range_end_is_clamped_to_file_size():
    assert parse_byte_range("bytes=90-500", 100) == (206, 90, 99)


def test_invalid_or_unsatisfiable_ranges_are_rejected():
    assert parse_byte_range("bytes=100-", 100) is None
    assert parse_byte_range("bytes=20-10", 100) is None
    assert parse_byte_range("bytes=0-1,4-5", 100) is None
    assert parse_byte_range("items=0-1", 100) is None
    assert parse_byte_range("bytes=-0", 100) is None


def test_empty_file_has_no_valid_range():
    assert parse_byte_range(None, 0) is None


def test_manifest_clip_resolves_only_files_inside_job_output(monkeypatch, tmp_path):
    job_id = "a" * 32
    clip_id = job_id + "-clip-001"
    workspace = tmp_path / "workspace"
    output = tmp_path / "output"
    job_dir = workspace / job_id
    out_job = output / job_id
    job_dir.mkdir(parents=True)
    out_job.mkdir(parents=True)
    video = out_job / "clip.mp4"
    video.write_bytes(b"fake-mp4-data")
    manifest_path = job_dir / "manifest.json"
    manifest = {
        "job_id": job_id,
        "status": "completed",
        "video_processing": {"aspect_ratio": "9:16"},
        "clips": [{"clip_id": clip_id, "video_url": str(video), "duration_seconds": 15}],
    }
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    settings = SimpleNamespace(storage_driver="local", workspace=workspace, output_directory=output)
    monkeypatch.setattr(preview, "_read_record", lambda value: {"status": "completed", "manifest_path": str(manifest_path)})
    monkeypatch.setattr(preview.Settings, "from_env", lambda: settings)

    resolved, clip, loaded = preview._manifest_clip(job_id, clip_id)
    assert resolved == video.resolve()
    assert clip["clip_id"] == clip_id
    assert loaded["job_id"] == job_id


def test_manifest_clip_rejects_path_outside_output_directory(monkeypatch, tmp_path):
    job_id = "b" * 32
    clip_id = job_id + "-clip-001"
    workspace = tmp_path / "workspace"
    output = tmp_path / "output"
    job_dir = workspace / job_id
    job_dir.mkdir(parents=True)
    outside = tmp_path / "private.mp4"
    outside.write_bytes(b"not-allowed")
    manifest_path = job_dir / "manifest.json"
    manifest_path.write_text(json.dumps({
        "job_id": job_id,
        "status": "completed",
        "clips": [{"clip_id": clip_id, "video_url": str(outside)}],
    }), encoding="utf-8")
    settings = SimpleNamespace(storage_driver="local", workspace=workspace, output_directory=output)
    monkeypatch.setattr(preview, "_read_record", lambda value: {"status": "completed", "manifest_path": str(manifest_path)})
    monkeypatch.setattr(preview.Settings, "from_env", lambda: settings)

    with pytest.raises(PermissionError):
        preview._manifest_clip(job_id, clip_id)


def test_preview_ticket_is_random_and_resolves_to_the_verified_clip(monkeypatch, tmp_path):
    job_id = "c" * 32
    clip_id = job_id + "-clip-001"
    video = tmp_path / "clip.mp4"
    video.write_bytes(b"fake-mp4-data")
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    clip = {"clip_id": clip_id, "title": "Preview", "duration_seconds": 15}
    manifest = {"video_processing": {"aspect_ratio": "9:16", "output_resolution": "1080x1920"}}
    monkeypatch.setattr(preview, "_manifest_clip", lambda *_: (video, clip, manifest))
    monkeypatch.setattr(preview.Settings, "from_env", lambda: SimpleNamespace(workspace=workspace))

    result = preview.issue_preview_ticket(job_id, clip_id, "http://127.0.0.1:8766")
    token = result["stream_url"].rsplit("/", 1)[-1]
    assert len(token) >= 40
    assert result["stream_url"].startswith("http://127.0.0.1:8766/media/")
    assert preview.lookup_ticket(token) == video
    assert result["size_bytes"] == len(b"fake-mp4-data")
