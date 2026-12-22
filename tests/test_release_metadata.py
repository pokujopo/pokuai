from __future__ import annotations

import re
import tomllib
from pathlib import Path
from unittest.mock import patch

import smartcut
from smartcut import cli
from smartcut.update_service import USER_AGENT, _validate_manifest

ROOT = Path(__file__).resolve().parents[1]


def test_cli_package_versions_are_aligned():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = project["project"]["version"]
    assert version == "0.2.5"
    assert smartcut.__version__ == version
    assert USER_AGENT == f"PokuAI-Updater/{version}"


def test_source_checkout_cli_version_uses_package_version():
    with patch("smartcut.cli.importlib.metadata.version", side_effect=cli.importlib.metadata.PackageNotFoundError):
        assert cli._version() == f"{smartcut.__version__} (source checkout)"


def test_updater_accepts_v025_official_wheel_with_matching_filename():
    url = "https://github.com/pokujopo/pokuai/releases/download/v0.2.5/pokuai_engine-0.2.5-py3-none-any.whl"
    payload = {"version": "0.2.5", "wheel_url": url, "sha256": "a" * 64}
    result = _validate_manifest(payload, "https://pokuai.online/releases/latest.json")
    assert result["version"] == "0.2.5"


def test_updater_rejects_wheel_filename_version_mismatch():
    url = "https://github.com/pokujopo/pokuai/releases/download/v0.2.5/pokuai_engine-0.2.4-py3-none-any.whl"
    payload = {"version": "0.2.5", "wheel_url": url, "sha256": "a" * 64}
    try:
        _validate_manifest(payload, "https://pokuai.online/releases/latest.json")
    except ValueError as exc:
        assert "filename" in str(exc).lower()
    else:
        raise AssertionError("Updater accepted a wheel filename for a different version")
