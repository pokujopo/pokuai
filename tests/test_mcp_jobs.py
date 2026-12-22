from __future__ import annotations

import pytest

from smartcut.mcp_jobs import _JOB_ID_RE, validate_job_options


def test_mcp_job_options_accept_supported_values():
    result = validate_job_options(60, 8, "9:16", "auto", "bold_highlight", "POKUAI")
    assert result["clip_duration_seconds"] == 60
    assert result["max_clips"] == 8
    assert result["aspect_ratio"] == "9:16"


@pytest.mark.parametrize("duration", [14, 601, True])
def test_mcp_rejects_invalid_clip_duration(duration):
    with pytest.raises(ValueError):
        validate_job_options(duration, 5, "9:16", "auto", "bold_highlight", "POKUAI")


@pytest.mark.parametrize("maximum", [0, 51, True])
def test_mcp_rejects_invalid_clip_count(maximum):
    with pytest.raises(ValueError):
        validate_job_options(60, maximum, "9:16", "auto", "bold_highlight", "POKUAI")


def test_mcp_rejects_unsupported_aspect_ratio():
    with pytest.raises(ValueError):
        validate_job_options(60, 5, "3:2", "auto", "bold_highlight", "POKUAI")


def test_mcp_rejects_unsupported_framing_and_caption_template():
    with pytest.raises(ValueError):
        validate_job_options(60, 5, "9:16", "teleport", "bold_highlight", "POKUAI")
    with pytest.raises(ValueError):
        validate_job_options(60, 5, "9:16", "auto", "comic", "POKUAI")


def test_job_ids_are_fixed_length_hex_only():
    assert _JOB_ID_RE.fullmatch("a" * 32)
    assert not _JOB_ID_RE.fullmatch("../manifest")
    assert not _JOB_ID_RE.fullmatch("a" * 31)
