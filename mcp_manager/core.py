from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from typing import Mapping

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765
MIN_MCP_CLI_VERSION = (0, 2, 5)
_VERSION_PATTERN = re.compile(r"PokuAI\s+(\d+)\.(\d+)\.(\d+)", re.IGNORECASE)


def validate_port(value: str | int) -> int:
    try:
        port = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Port must be a number between 1024 and 65535.") from exc
    if not 1024 <= port <= 65535:
        raise ValueError("Port must be between 1024 and 65535.")
    return port


def local_endpoint(port: str | int = DEFAULT_PORT) -> str:
    return f"http://{DEFAULT_HOST}:{validate_port(port)}/mcp"


def parse_cli_version(output: str) -> tuple[int, int, int] | None:
    match = _VERSION_PATTERN.search(output or "")
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def cli_supports_mcp(output: str) -> bool:
    version = parse_cli_version(output)
    return version is not None and version >= MIN_MCP_CLI_VERSION


def find_pokuai_executable(
    env: Mapping[str, str] | None = None,
    which=shutil.which,
    home: Path | None = None,
) -> str | None:
    values = os.environ if env is None else env
    candidates: list[Path] = []
    path_hit = which("pokuai", path=values.get("PATH"))
    if path_hit:
        candidates.append(Path(path_hit))

    user_home = home or Path(values.get("USERPROFILE") or Path.home())
    custom_home = values.get("POKUAI_HOME", "").strip()
    if custom_home:
        base = Path(custom_home).expanduser()
        candidates.append(base / "venv" / "Scripts" / "pokuai.exe")
        candidates.append(base / "venv" / "bin" / "pokuai")

    local_app_data = values.get("LOCALAPPDATA", "").strip()
    if local_app_data:
        candidates.append(Path(local_app_data) / "PokuAI" / "venv" / "Scripts" / "pokuai.exe")
    candidates.append(user_home / "AppData" / "Local" / "PokuAI" / "venv" / "Scripts" / "pokuai.exe")

    seen: set[str] = set()
    for candidate in candidates:
        try:
            resolved = candidate.expanduser().resolve(strict=True)
        except (OSError, RuntimeError):
            continue
        key = str(resolved).casefold()
        if key in seen:
            continue
        seen.add(key)
        if resolved.is_file():
            return str(resolved)
    return None


def build_stdio_config(executable: str | Path) -> str:
    command = str(Path(executable).expanduser().resolve())
    payload = {
        "mcpServers": {
            "pokuai": {
                "command": command,
                "args": ["mcp", "serve", "--transport", "stdio"],
            }
        }
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)
