from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_public_mcp_commands_are_shell_neutral_one_liners():
    page = (ROOT / "site/mcp/index.html").read_text(encoding="utf-8")
    assert "pokuai mcp serve --transport streamable-http --host 127.0.0.1 --port 8765" in page
    assert "npx -y mcp-remote@0.19.0 http://127.0.0.1:8765/mcp --allow-http --transport http-only" in page
    assert not re.search(r"pokuai mcp serve\s*\\\s*--transport", page)
    assert "Windows PowerShell" in page
    assert "Windows Command Prompt" in page


def test_docs_explain_shell_line_continuation_rules():
    mcp = (ROOT / "docs/MCP_CLI.md").read_text(encoding="utf-8")
    guide = (ROOT / "docs/USER_GUIDE.md").read_text(encoding="utf-8")
    updates = (ROOT / "docs/UPDATE_SERVICE.md").read_text(encoding="utf-8")
    assert "PowerShell" in mcp and "Command Prompt" in mcp
    assert "Bash" in guide and "PowerShell" in guide and "Command Prompt" in guide
    assert "pokuai update-check" in updates and "pokuai update" in updates
