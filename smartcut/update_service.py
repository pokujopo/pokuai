from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_MANIFEST_URL = "https://pokuai.online/releases/latest.json"  # POKUAI_LEGACY_UPDATE_COMPAT_V1
USER_AGENT = "PokuAI-Updater/0.2.6"
MAX_MANIFEST_BYTES = 128 * 1024
MAX_WHEEL_BYTES = 50 * 1024 * 1024
DEFAULT_RELEASE_WHEEL_BASE_URL = "https://pokuai.online/releases/wheels/"


def _user_config_dir() -> Path:
    override = os.getenv("POKUAI_CONFIG_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    system = platform.system()
    if system == "Windows":
        return Path(os.getenv("APPDATA", Path.home())) / "PokuAI"
    if system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "PokuAI"
    return Path(os.getenv("XDG_CONFIG_HOME", Path.home() / ".config")) / "pokuai"


def _load_user_env() -> None:
    # Keep the same per-user configuration locations as smartcut.config.
    try:
        from dotenv import load_dotenv
    except Exception:
        return
    config_dir = _user_config_dir()
    candidates = (config_dir / ".env", Path.cwd() / ".env")
    for candidate in candidates:
        if candidate.is_file():
            load_dotenv(candidate, override=False)


def _cache_path() -> Path:
    system = platform.system()
    if system == "Windows":
        base = Path(os.getenv("LOCALAPPDATA", Path.home())) / "PokuAI" / "Cache"
    elif system == "Darwin":
        base = Path.home() / "Library" / "Caches" / "PokuAI"
    else:
        base = Path(os.getenv("XDG_CACHE_HOME", Path.home() / ".cache")) / "pokuai"
    return base / "update-check.json"


def _version_tuple(value: str) -> tuple[int, int, int]:
    if not isinstance(value, str) or not re.fullmatch(r"\d+\.\d+\.\d+", value.strip()):
        raise ValueError("Version must use stable MAJOR.MINOR.PATCH format.")
    return tuple(int(part) for part in value.strip().split("."))  # type: ignore[return-value]


def _manifest_url() -> str:
    _load_user_env()
    value = os.getenv("POKUAI_UPDATE_MANIFEST_URL", DEFAULT_MANIFEST_URL).strip()
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme != "https" or not parsed.netloc:
        raise ValueError("PokuAI update manifest URL must use HTTPS.")
    return value


def _read_cache() -> dict[str, Any] | None:
    path = _cache_path()
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict) and isinstance(payload.get("manifest"), dict):
            return payload
    except (OSError, ValueError, TypeError):
        pass
    return None


def _write_cache(manifest: dict[str, Any]) -> None:
    path = _cache_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"checked_at": int(time.time()), "manifest": manifest}
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    try:
        os.chmod(temp, 0o600)
    except OSError:
        pass
    temp.replace(path)


def _validate_manifest(payload: Any, manifest_url: str) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("Update manifest must be a JSON object.")
    version = payload.get("version")
    _version_tuple(version)
    wheel_url = payload.get("wheel_url")
    sha256 = payload.get("sha256")
    if not isinstance(wheel_url, str):
        raise ValueError("Manifest is missing wheel_url.")
    wheel = urllib.parse.urlparse(wheel_url)
    manifest = urllib.parse.urlparse(manifest_url)
    if wheel.scheme != "https" or not wheel.netloc:
        raise ValueError("Release wheel URL must use HTTPS.")
    # Accept either a same-origin HTTPS wheel or an asset from this exact
    # repository's GitHub Releases. GitHub Pages hosts the manifest, while
    # GitHub Releases hosts the immutable wheel artifact.
    same_host = (
        wheel.hostname == manifest.hostname
        and wheel.port == manifest.port
        and wheel.username is None
        and wheel.password is None
        and not wheel.query
        and not wheel.fragment
    )
    wheel_parts = wheel.path.split("/")
    official_github_release = (
        wheel.hostname == "github.com"
        and wheel.username is None
        and wheel.password is None
        and wheel.port is None
        and not wheel.query
        and not wheel.fragment
        and len(wheel_parts) == 7
        and wheel_parts[:6] == ["", "pokujopo", "pokuai", "releases", "download", f"v{version}"]
        and wheel_parts[6].lower().endswith(".whl")
    )
    if not (same_host or official_github_release):
        raise ValueError(
            "Release wheel must be hosted on the manifest origin or the official "
            "pokujopo/pokuai GitHub Release URL."
        )
    if not wheel.path.lower().endswith(".whl"):
        raise ValueError("Release artifact must be a Python wheel (.whl).")
    wheel_name = Path(wheel.path).name
    if not wheel_name.startswith(f"pokuai_engine-{version}-"):
        raise ValueError("Release wheel filename must match the manifest version.")
    if wheel.username is not None or wheel.password is not None or wheel.fragment:
        raise ValueError("Release wheel URL must not contain credentials or a fragment.")
    if not isinstance(sha256, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha256):
        raise ValueError("Manifest sha256 must contain exactly 64 hexadecimal characters.")
    notes = payload.get("release_notes", "")
    if not isinstance(notes, str):
        notes = ""
    return {
        "version": version,
        "wheel_url": wheel_url,
        "sha256": sha256.lower(),
        "release_notes": notes[:4000],
        "published_at": str(payload.get("published_at", ""))[:80],
    }


def _fetch_manifest(timeout: float = 2.5) -> dict[str, Any]:
    url = _manifest_url()
    request = urllib.request.Request(
        url,
        headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        method="GET",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"Update service returned HTTP {response.status}.")
        raw = response.read(MAX_MANIFEST_BYTES + 1)
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("Update manifest exceeds the allowed size.")
    payload = json.loads(raw.decode("utf-8"))
    manifest = _validate_manifest(payload, url)
    _write_cache(manifest)
    return manifest


def _get_manifest(force: bool = False) -> dict[str, Any] | None:
    cache = _read_cache()
    interval_hours = os.getenv("POKUAI_UPDATE_CHECK_INTERVAL_HOURS", "24")
    try:
        interval = max(1, min(168, int(interval_hours))) * 3600
    except ValueError:
        interval = 24 * 3600
    if not force and cache:
        checked_at = cache.get("checked_at", 0)
        if isinstance(checked_at, (int, float)) and time.time() - checked_at < interval:
            return cache["manifest"]
    try:
        return _fetch_manifest()
    except Exception:
        # Offline, endpoint not published yet, or temporary service failure:
        # never stop the user's local video workflow.
        return cache["manifest"] if cache else None


def _is_newer(current: str, latest: str) -> bool:
    return _version_tuple(latest) > _version_tuple(current)


def maybe_notify(current_version: str) -> None:
    """Non-blocking best-effort check on normal CLI invocations."""
    if os.getenv("POKUAI_DISABLE_UPDATE_CHECK", "").strip().lower() in {"1", "true", "yes", "on"}:
        return
    if os.getenv("POKUAI_UPDATE_CHECK", "enabled").strip().lower() in {"0", "false", "off", "disabled"}:
        return
    try:
        manifest = _get_manifest(force=False)
        if manifest and _is_newer(current_version, manifest["version"]):
            print_update_notice(current_version, manifest)
    except Exception:
        return


def print_update_notice(current_version: str, manifest: dict[str, Any]) -> None:
    print(
        "\nPokuAI update available: " + current_version + " -> " + manifest["version"]
        + "\nRelease notes: " + (manifest.get("release_notes") or "See https://pokujopo.github.io/pokuai/")
        + "\nRun `pokuai update` to install it.\n",
        file=sys.stderr,
    )


def run_update_check(current_version: str) -> int:
    try:
        manifest = _get_manifest(force=True)
    except Exception as exc:
        print(f"PokuAI update check failed: {exc}", file=sys.stderr)
        return 1
    if not manifest:
        print("PokuAI update service is unavailable. Check your internet connection or try again later.")
        return 0
    try:
        if _is_newer(current_version, manifest["version"]):
            print_update_notice(current_version, manifest)
        else:
            print(f"PokuAI is up to date ({current_version}).")
    except ValueError as exc:
        print(f"PokuAI update metadata error: {exc}", file=sys.stderr)
        return 1
    return 0


def _is_editable_install() -> bool:
    try:
        from importlib.metadata import distribution
        raw = distribution("pokuai-engine").read_text("direct_url.json")
        if raw:
            data = json.loads(raw)
            return bool((data.get("dir_info") or {}).get("editable"))
    except Exception:
        pass
    return False


def run_update(current_version: str) -> int:
    if _is_editable_install():
        print(
            "This is an editable developer installation. Update the source checkout with Git; "
            "the self-updater is for normal installed releases.",
            file=sys.stderr,
        )
        return 2

    try:
        manifest = _fetch_manifest(timeout=8.0)
        if not _is_newer(current_version, manifest["version"]):
            print(f"PokuAI is already up to date ({current_version}).")
            return 0

        print(f"Updating PokuAI {current_version} -> {manifest['version']} ...")
        request = urllib.request.Request(
            manifest["wheel_url"],
            headers={"User-Agent": USER_AGENT},
            method="GET",
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            final_url = urllib.parse.urlparse(response.geturl())
            if final_url.scheme != "https":
                raise ValueError("Release download redirected away from HTTPS.")
            data = response.read(MAX_WHEEL_BYTES + 1)
        if not data or len(data) > MAX_WHEEL_BYTES:
            raise ValueError("Release wheel is empty or exceeds the 50 MB limit.")
        digest = hashlib.sha256(data).hexdigest()
        if digest != manifest["sha256"]:
            raise ValueError("Release SHA-256 verification failed; update was not installed.")

        with tempfile.TemporaryDirectory(prefix="pokuai-update-") as temp_dir:
            filename = Path(urllib.parse.urlparse(manifest["wheel_url"]).path).name
            if not filename.endswith(".whl"):
                raise ValueError("Invalid wheel filename in release manifest.")
            wheel_path = Path(temp_dir) / filename
            wheel_path.write_bytes(data)
            result = subprocess.run(
                [sys.executable, "-m", "pip", "install", "--upgrade", str(wheel_path)],
                check=False,
            )
            if result.returncode != 0:
                print("PokuAI update failed during package installation.", file=sys.stderr)
                return result.returncode or 1

        print(f"PokuAI updated to {manifest['version']}. Run your command again to use the new version.")
        return 0
    except urllib.error.URLError as exc:
        print(f"PokuAI update could not reach the release server: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"PokuAI update failed safely: {exc}", file=sys.stderr)
        return 1
