from pathlib import Path
import re


def _player_source() -> str:
    return (Path(__file__).resolve().parents[1] / "smartcut" / "mcp_server.py").read_text(encoding="utf-8")


def _player_html() -> str:
    source = _player_source()
    match = re.search(r'_VIDEO_PLAYER_HTML = r"{3}(.*?)"{3}', source, re.DOTALL)
    assert match, "MCP video player HTML block was not found"
    return match.group(1)


def test_player_declares_inline_and_fullscreen_modes():
    html = _player_html()
    assert "availableDisplayModes:['inline','fullscreen']" in html


def test_player_uses_host_display_mode_request_and_checks_host_support():
    html = _player_html()
    assert "ui/request-display-mode" in html
    assert "available.includes(mode)" in html
    assert "ui/notifications/host-context-changed" in html


def test_player_has_portrait_safe_responsive_video_layout():
    html = _player_html()
    assert ".player{display:block;width:auto;height:auto;max-width:100%" in html
    assert "object-fit:contain" in html
    assert "player.style.aspectRatio=width+' / '+height" in html


def test_player_has_fullscreen_app_layout_and_browser_fallback():
    html = _player_html()
    assert "html.host-fullscreen .card" in html
    assert "document.documentElement.requestFullscreen()" in html
    assert "document.exitFullscreen()" in html


def test_server_uses_versioned_player_resource_uri():
    source = _player_source()
    assert source.count("ui://pokuai/video-player-v2.html") == 2
