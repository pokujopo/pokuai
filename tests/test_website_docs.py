from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href")
            if href:
                self.hrefs.append(href)


def test_public_documentation_pages_exist_and_describe_mcp():
    required = ["features/index.html", "docs/index.html", "docs/legacy-upgrade/index.html", "mcp/index.html"]
    for rel in required:
        assert (SITE / rel).is_file(), rel
    mcp = (SITE / "mcp/index.html").read_text(encoding="utf-8")
    for needle in ("pokuai_get_capabilities", "pokuai_create_clips", "pokuai_preview_clip", "streamable-http", "--transport stdio", "smart_fullscreen_crop"):
        assert needle in mcp, needle


def test_new_website_pages_have_no_broken_local_links():
    pages = [SITE / "features/index.html", SITE / "docs/index.html", SITE / "docs/legacy-upgrade/index.html", SITE / "mcp/index.html"]
    for page in pages:
        parser = Links()
        parser.feed(page.read_text(encoding="utf-8"))
        for href in parser.hrefs:
            parsed = urlparse(href)
            if parsed.scheme or parsed.netloc or href.startswith("#"):
                continue
            target = (page.parent / parsed.path).resolve()
            if parsed.path.endswith("/") or not target.suffix:
                target = target / "index.html"
            assert target.is_file(), f"Broken link in {page.relative_to(ROOT)}: {href}"


def test_sitemap_lists_all_public_pages():
    sitemap = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    for url in ("https://pokuai.online/", "https://pokuai.online/features/", "https://pokuai.online/docs/", "https://pokuai.online/docs/legacy-upgrade/", "https://pokuai.online/mcp/", "https://pokuai.online/releases/"):
        assert url in sitemap
