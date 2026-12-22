from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
HOMEPAGE = ROOT / "site" / "index.html"


def test_homepage_terminal_section_shows_cross_shell_mcp_command():
    html = HOMEPAGE.read_text(encoding="utf-8")
    command = (
        "pokuai mcp serve --transport streamable-http "
        "--host 127.0.0.1 --port 8765"
    )

    assert "POKUAI_MCP_TERMINAL_COMMAND_V1" in html
    assert command in html
    assert "PowerShell, CMD, Linux &amp; macOS" in html
    assert "Keep the terminal open" in html


def test_homepage_mcp_command_points_to_local_endpoint_and_guide():
    html = HOMEPAGE.read_text(encoding="utf-8")

    assert "http://127.0.0.1:8765/mcp" in html
    assert 'href="mcp/"' in html
    assert "MCP integration guide" in html


def test_homepage_mcp_card_spans_terminal_grid():
    html = HOMEPAGE.read_text(encoding="utf-8")

    assert "POKUAI_MCP_TERMINAL_CARD_STYLE_V1" in html
    assert ".terminal-mcp-card { grid-column: 1 / -1; }" in html
