from __future__ import annotations

import json
from pathlib import Path

from mcp_manager.core import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    build_stdio_config,
    cli_supports_mcp,
    find_pokuai_executable,
    local_endpoint,
    parse_cli_version,
    validate_port,
)


def test_local_endpoint_is_loopback_and_contains_mcp_path():
    assert local_endpoint(DEFAULT_PORT) == "http://127.0.0.1:8765/mcp"
    assert DEFAULT_HOST == "127.0.0.1"


def test_port_validation_rejects_invalid_or_privileged_values():
    for value in ("abc", "0", "80", "65536", -1):
        try:
            validate_port(value)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Invalid port was accepted: {value!r}")


def test_cli_version_gate_requires_mcp_capable_release():
    assert parse_cli_version("PokuAI 0.2.6") == (0, 2, 6)
    assert cli_supports_mcp("PokuAI 0.2.5")
    assert not cli_supports_mcp("PokuAI 0.2.4")
    assert not cli_supports_mcp("not a PokuAI version")


def test_stdio_config_uses_absolute_executable_and_stdio_transport(tmp_path):
    executable = tmp_path / "PokuAI CLI" / "pokuai.exe"
    config = json.loads(build_stdio_config(executable))
    server = config["mcpServers"]["pokuai"]
    assert server["command"] == str(executable.resolve())
    assert server["args"] == ["mcp", "serve", "--transport", "stdio"]


def test_cli_discovery_checks_standard_windows_install_location(tmp_path):
    local = tmp_path / "LocalAppData"
    exe = local / "PokuAI" / "venv" / "Scripts" / "pokuai.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"test")
    env = {"LOCALAPPDATA": str(local), "PATH": ""}
    found = find_pokuai_executable(env=env, which=lambda _name, path=None: None, home=tmp_path)
    assert found == str(exe.resolve())


def test_cli_discovery_honours_pokuai_home_override(tmp_path):
    base = tmp_path / "custom-pokuai"
    exe = base / "venv" / "Scripts" / "pokuai.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"test")
    env = {"POKUAI_HOME": str(base), "PATH": ""}
    found = find_pokuai_executable(env=env, which=lambda _name, path=None: None, home=tmp_path)
    assert found == str(exe.resolve())


def test_homepage_links_the_windows_mcp_manager():
    from pathlib import Path
    page = Path("site/index.html").read_text(encoding="utf-8")
    assert 'href="mcp-manager/"' in page


def test_mcp_manager_release_workflow_is_windows_only_and_tagged_separately():
    from pathlib import Path
    workflow = Path(".github/workflows/mcp-manager-release.yml").read_text(encoding="utf-8")
    assert '"mcp-manager-v*"' in workflow
    assert "runs-on: windows-latest" in workflow
    assert "PokuAI-MCP-Manager" in workflow
    assert "python -m pip install --upgrade pip pyinstaller pytest" in workflow
    assert "--self-test" in workflow
    assert "[PASS] Packaged MCP Manager self-test." in workflow
    assert "softprops/action-gh-release@v2" in workflow


def test_workbench_version_is_bumped_independently():
    import json
    from pathlib import Path
    package = json.loads(Path("desktop/package.json").read_text(encoding="utf-8"))
    assert package["version"] == "0.1.5"


def test_manager_self_test_does_not_require_tkinter():
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-m", "mcp_manager.app", "--self-test"],
        cwd=Path(__file__).resolve().parents[1],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""  # Windowed-safe self-test is intentionally silent.


def test_packaged_launcher_runs_without_tkinter():
    import subprocess
    import sys

    root = Path(__file__).resolve().parents[1]
    result = subprocess.run(
        [sys.executable, "-m", "mcp_manager.launcher", "--self-test"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    assert result.stderr == ""


def test_windows_build_uses_package_launcher():
    workflow = Path(".github/workflows/mcp-manager-release.yml").read_text(encoding="utf-8")
    assert "mcp_manager/launcher.py" in workflow
    assert "--paths ." in workflow


def test_manager_uses_existing_workbench_p_symbol_without_old_leaf_ico():
    app = Path("mcp_manager/app.py").read_text(encoding="utf-8")
    workflow = Path(".github/workflows/mcp-manager-release.yml").read_text(encoding="utf-8")

    assert 'desktop" / "assets" / "pokuai-app-icon.png' in app
    assert 'Path(sys._MEIPASS) / "assets" / "pokuai-app-icon.png"' in app
    assert "self.root.iconphoto(True, self.logo_image)" in app
    assert '--icon dist/mcp-manager/pokuai-mcp-manager.ico' in workflow
    assert '--add-data "desktop/assets/pokuai-app-icon.png;assets"' in workflow
    assert "pokuai.ico" not in workflow
