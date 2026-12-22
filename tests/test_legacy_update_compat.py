from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

from smartcut.update_service import (
    DEFAULT_MANIFEST_URL,
    DEFAULT_RELEASE_WHEEL_BASE_URL,
    _validate_manifest,
)

ROOT = Path(__file__).resolve().parents[1]


def test_default_updater_uses_legacy_compatible_canonical_origin():
    assert DEFAULT_MANIFEST_URL == "https://pokuai.online/releases/latest.json"
    assert DEFAULT_RELEASE_WHEEL_BASE_URL == "https://pokuai.online/releases/wheels/"


def test_manifest_wheel_is_accepted_by_current_updater():
    wheel_url = DEFAULT_RELEASE_WHEEL_BASE_URL + "pokuai_engine-0.2.6-py3-none-any.whl"
    payload = {"version": "0.2.6", "wheel_url": wheel_url, "sha256": "a" * 64}
    result = _validate_manifest(payload, DEFAULT_MANIFEST_URL)
    assert result["version"] == "0.2.6"


def test_manifest_shape_remains_compatible_with_v023_same_host_validator():
    wheel_url = DEFAULT_RELEASE_WHEEL_BASE_URL + "pokuai_engine-0.2.6-py3-none-any.whl"
    manifest = urlparse(DEFAULT_MANIFEST_URL)
    wheel = urlparse(wheel_url)
    # This reproduces the v0.2.3 compatibility contract without importing old code.
    assert wheel.scheme == "https"
    assert wheel.hostname == manifest.hostname
    assert wheel.path.lower().endswith(".whl")
    assert re.fullmatch(r"[0-9a-f]{64}", "a" * 64)


def test_updater_rejects_untrusted_wheel_host():
    payload = {
        "version": "0.2.6",
        "wheel_url": "https://downloads.example.invalid/pokuai_engine-0.2.6-py3-none-any.whl",
        "sha256": "a" * 64,
    }
    try:
        _validate_manifest(payload, DEFAULT_MANIFEST_URL)
    except ValueError as exc:
        assert "manifest origin" in str(exc).lower() or "official" in str(exc).lower()
    else:
        raise AssertionError("Updater accepted an untrusted wheel host")


def test_pages_workflow_mirrors_only_the_verified_wheel_to_canonical_origin():
    workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf-8")
    assert 'wheel_dir = Path("site/releases/wheels")' in workflow
    assert "shutil.copy2(wheel, published_wheel)" in workflow
    assert '"https://pokuai.online/releases/wheels/"' in workflow
    assert 'if tuple(int(part) for part in version.split(".")) >= (0, 2, 6):' in workflow
    assert "published_hash != actual" in workflow


def test_legacy_upgrade_docs_explain_preservation_and_release_tag():
    guide = (ROOT / "docs/LEGACY_UPGRADE.md").read_text(encoding="utf-8")
    for needle in (
        "v0.2.6",
        "v0.2.3",
        "v0.2.5",
        "APPDATA",
        "LOCALAPPDATA",
        "POKUAI_HOME",
        "do not uninstall",
        "pokuai update",
    ):
        assert needle.lower() in guide.lower(), needle


def test_installers_explicitly_preserve_existing_configuration_and_venv():
    bash = (ROOT / "install.sh").read_text(encoding="utf-8")
    powershell = (ROOT / "install.ps1").read_text(encoding="utf-8")
    assert 'if [[ -x "$VENV/bin/python" ]]' in bash
    assert 'if [[ ! -f "$CONFIG/.env"' in bash
    assert "Reusing existing virtual environment" in powershell
    assert "Existing .env preserved" in powershell

# POKUAI_V026_LEGACY_GUIDE_SUBSHELL_TEST_V1
def test_linux_legacy_upgrade_commands_run_in_subshell():
    for path in (ROOT / "docs/LEGACY_UPGRADE.md", ROOT / "site/docs/legacy-upgrade/index.html"):
        content = path.read_text(encoding="utf-8")
        assert "(\n  set -euo pipefail\n" in content
        assert "trap " in content and "$upgrade_dir" in content and "EXIT" in content
        assert "pokuai update-check\n)" in content
