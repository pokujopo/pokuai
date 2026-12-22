from pathlib import Path


def test_readme_promotes_mcp_support_near_the_top():
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    opening = readme[: readme.find("## Workbench features")]
    assert "MCP server integration" in opening
    assert "[MCP Integration](docs/MCP_CLI.md)" in opening


def test_readme_documents_mcp_cli_capabilities():
    readme = (Path(__file__).resolve().parents[1] / "README.md").read_text(encoding="utf-8")
    assert "MCP server with six tools over STDIO and Streamable HTTP" in readme
