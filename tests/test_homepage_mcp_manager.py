from pathlib import Path


def test_homepage_promotes_standalone_windows_mcp_manager():
    page = Path("site/index.html").read_text(encoding="utf-8")

    assert page.count("<!-- POKUAI_HOME_MCP_MANAGER_PROMO_V1 -->") == 1
    hero_start = page.index('<section class="hero shell">')
    hero_end = page.index('</section></section>', hero_start)
    promo_start = page.index("<!-- POKUAI_HOME_MCP_MANAGER_PROMO_V1 -->")
    benefits_start = page.index('<section class="benefit-strip shell"', promo_start)
    assert promo_start > hero_end  # promo must not become a third hero-grid item
    assert promo_start < benefits_start
    assert 'class="mcp-manager-promo shell"' in page
    assert 'href="mcp-manager/"' in page
    assert 'href="mcp/"' in page
    assert "Windows 10 / 11" in page
    assert "No Desktop Workbench required" in page
    assert "PokuAI CLI 0.2.5+ required" in page
    assert "127.0.0.1" in page
    assert "The PokuAI CLI engine does the video processing" in page


def test_homepage_mcp_manager_promo_has_responsive_styles():
    page = Path("site/index.html").read_text(encoding="utf-8")

    assert "/* POKUAI_HOME_MCP_MANAGER_PROMO_V1 */" in page
    assert ".mcp-manager-promo" in page
    assert "@media (max-width: 760px)" in page
    assert 'aria-labelledby="mcp-manager-promo-title"' in page
