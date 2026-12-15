from __future__ import annotations

import html
import xml.etree.ElementTree as ET
from pathlib import Path


SVG_DIRECTORY = Path(__file__).resolve().parent / "assets" / "templates"

TEMPLATES = {
    "news_bulletin": {
        "file": "news-authority.svg",
        "count": 23,
        "keep": {0, *range(13, 23)},
        "headline": 18,
        "subtitle": 20,
        "brand": 22,
        "headline_limit": 32,
        "subtitle_limit": 52,
        "lower_third": range(15, 23),
        "labels": {14: "LIVE NEWS", 17: "BREAKING NEWS"},
    },
    "podcast_pro": {
        "file": "podcast-signature.svg",
        "count": 24,
        "keep": {0, *range(16, 24)},
        "headline": 21,
        "subtitle": 22,
        "brand": 23,
        "headline_limit": 28,
        "subtitle_limit": 52,
        "lower_third": range(18, 24),
        "labels": {17: "PODCAST PRO", 20: "THE CONVERSATION"},
    },
    "tech_brief": {
        "file": "tech-editorial.svg",
        "count": 20,
        "keep": {0, *range(12, 20)},
        "headline": 17,
        "subtitle": 18,
        "brand": 19,
        "headline_limit": 32,
        "subtitle_limit": 52,
        "lower_third": range(14, 20),
        "labels": {13: "TECH BRIEF", 16: "TEKNOLOJIA"},
    },
    "documentary_pro": {
        "file": "documentary-pro.svg",
        "count": 21,
        "keep": {0, *range(13, 21)},
        "headline": 18,
        "subtitle": 19,
        "brand": 20,
        "headline_limit": 30,
        "subtitle_limit": 52,
        "lower_third": range(15, 21),
        "labels": {14: "DOCUMENTARY", 17: "HISTORIA YETU"},
    },
}


def _fit_text(value: object, maximum: int) -> str:
    text = " ".join(str(value or "").split())

    if len(text) <= maximum:
        return text

    shortened = text[:maximum - 1].rsplit(" ", 1)[0].strip()
    return (shortened or text[:maximum - 1]).rstrip(" .,") + "…"


def create_template_overlay(
    template_id: str,
    clip: dict,
    brand_settings: dict | None,
    output_path: Path,
    width: int,
    height: int,
    design_settings: dict | None = None,
) -> Path | None:
    """
    Create a transparent, per-clip SVG overlay from the selected master SVG.

    The original SVG stays untouched. Dynamic title/subtitle are taken
    from the SmartCut clip metadata.
    """
    if template_id in {"none", "", None}:
        return None

    config = TEMPLATES.get(template_id)
    if not config:
        raise ValueError(f"Unsupported SVG template: {template_id}")

    source = SVG_DIRECTORY / config["file"]

    if not source.is_file():
        raise FileNotFoundError(f"SVG template not found: {source}")

    ET.register_namespace("", "http://www.w3.org/2000/svg")

    tree = ET.parse(source)
    root = tree.getroot()
    children = list(root)

    if len(children) != config["count"]:
        raise ValueError(
            f"{config['file']} structure changed: expected "
            f"{config['count']} elements, got {len(children)}."
        )

    # Confirm that the original graphic labels are still in the expected places.
    for index, expected in config["labels"].items():
        if " ".join("".join(children[index].itertext()).split()) != expected:
            raise ValueError(
                f"{config['file']} element {index} is not the expected "
                f"label {expected!r}."
            )

    design_settings = design_settings or {}
    headline_enabled = design_settings.get("headline_enabled", True)
    lower_third_enabled = design_settings.get("lower_third_enabled", True)

    keep = set(config["keep"])

    if not lower_third_enabled:
        keep.difference_update(config["lower_third"])

    for index, child in enumerate(children):
        if index not in keep:
            root.remove(child)

    if lower_third_enabled:
        title = _fit_text(
            clip.get("title") or "SmartCut highlight",
            config["headline_limit"],
        )

        subtitle = _fit_text(
            clip.get("overlay_subtitle")
            or clip.get("description")
            or clip.get("reason")
            or "",
            config["subtitle_limit"],
        )

        if not headline_enabled:
            title = ""
            subtitle = ""

        children[config["headline"]].text = title
        children[config["subtitle"]].text = subtitle

        brand = brand_settings or {}
        if brand.get("watermark_enabled", True):
            brand_text = _fit_text(
                brand.get("watermark_text") or "POKUPOST",
                32,
            )
        else:
            brand_text = ""

        children[config["brand"]].text = brand_text

    # XML serialization safely escapes user/AI text.
    svg_bytes = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )

    try:
        import cairosvg
    except ImportError as exc:
        raise RuntimeError(
            "CairoSVG is required for SVG template rendering."
        ) from exc

    output_path.parent.mkdir(parents=True, exist_ok=True)

    cairosvg.svg2png(
        bytestring=svg_bytes,
        write_to=str(output_path),
        output_width=width,
        output_height=height,
    )

    return output_path


def news_update_layout(width: int, height: int) -> dict:
    '''Return consistent geometry for the News Update video composition.'''
    frame_x = round(width * 0.09)
    frame_y = round(height * 0.15)
    frame_width = round(width * 0.82)
    frame_height = round(height * 0.43)
    border = max(8, round(width * 0.014))

    return {
        "frame_x": frame_x,
        "frame_y": frame_y,
        "frame_width": frame_width,
        "frame_height": frame_height,
        "video_x": frame_x + border,
        "video_y": frame_y + border,
        "video_width": frame_width - 2 * border,
        "video_height": frame_height - 2 * border,
        "wave_x": round(width * 0.18),
        "wave_y": round(height * 0.615),
        "wave_width": max(160, round(width * 0.64)),
        "wave_height": max(48, round(height * 0.055)),
        "panel_x": round(width * 0.06),
        "panel_y": round(height * 0.705),
        "panel_width": round(width * 0.88),
        "panel_height": round(height * 0.185),
    }


def _news_safe_color(value: object, fallback: str) -> str:
    value = str(value or "").strip()
    if (
        len(value) == 7
        and value.startswith("#")
        and all(char in "0123456789abcdefABCDEF" for char in value[1:])
    ):
        return value.upper()
    return fallback


def _news_adjust_color(value: str, factor: float) -> str:
    channels = [
        max(0, min(255, round(int(value[i:i + 2], 16) * factor)))
        for i in (1, 3, 5)
    ]
    return "#" + "".join(f"{channel:02X}" for channel in channels)


def _news_title_lines(value: object, maximum: int = 25, max_lines: int = 3) -> list[str]:
    words = " ".join(str(value or "").split()).split()
    if not words:
        return ["NEWS UPDATE"]

    lines = []
    current = ""
    truncated = False

    for word in words:
        candidate = (current + " " + word).strip()
        if len(candidate) > maximum and current:
            lines.append(current)
            current = word
            if len(lines) >= max_lines:
                truncated = True
                break
        else:
            current = candidate

    if len(lines) < max_lines and current:
        lines.append(current)
    elif current:
        truncated = True

    if len(lines) > max_lines:
        lines = lines[:max_lines]
        truncated = True

    if len(words) > sum(len(line.split()) for line in lines):
        truncated = True

    if truncated and lines:
        last = lines[-1].rstrip(" .,;:")
        lines[-1] = (last[:maximum - 1].rstrip() + "…") if len(last) >= maximum else last + "…"

    return lines[:max_lines]


def create_news_update_assets(
    clip: dict,
    brand_settings: dict | None,
    output_path: Path,
    width: int,
    height: int,
    design_settings: dict | None = None,
) -> tuple[Path, Path]:
    '''
    Create News Update background and foreground PNG assets.

    The central video window stays transparent in the foreground image.
    FFmpeg places the moving source video between the two PNG layers.
    '''
    try:
        import cairosvg
    except ImportError as exc:
        raise RuntimeError("CairoSVG is required for News Update rendering.") from exc

    design = design_settings or {}
    brand = brand_settings or {}
    layout = news_update_layout(width, height)

    primary = _news_safe_color(
        design.get("primary_color"),
        "#0758B7",
    )
    # The old default charcoal value maps to the News Update blue palette.
    if primary == "#101827":
        primary = "#0758B7"

    top_color = _news_adjust_color(primary, 1.35)
    bottom_color = _news_adjust_color(primary, 0.48)
    accent = _news_safe_color(design.get("accent_color"), "#D71920")
    if accent == "#F59E0B":
        accent = "#D71920"

    background_svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <linearGradient id="blue" x1="0" y1="0" x2="0.8" y2="1">
      <stop offset="0" stop-color="{top_color}"/>
      <stop offset="0.52" stop-color="{primary}"/>
      <stop offset="1" stop-color="{bottom_color}"/>
    </linearGradient>
    <pattern id="texture" width="76" height="76" patternUnits="userSpaceOnUse">
      <path d="M0 0 L76 76 M-19 19 L19 -19 M57 95 L95 57"
            stroke="#D9F0FF" stroke-width="1.2" opacity=".14"/>
      <circle cx="15" cy="20" r="2.2" fill="#FFFFFF" opacity=".17"/>
      <circle cx="58" cy="51" r="1.5" fill="#FFFFFF" opacity=".13"/>
    </pattern>
    <radialGradient id="glow">
      <stop offset="0" stop-color="#8CCBFF" stop-opacity=".20"/>
      <stop offset="1" stop-color="#8CCBFF" stop-opacity="0"/>
    </radialGradient>
  </defs>
  <rect width="100%" height="100%" fill="url(#blue)"/>
  <rect width="100%" height="100%" fill="url(#texture)"/>
  <ellipse cx="{width * 0.78:.1f}" cy="{height * 0.32:.1f}"
           rx="{width * 0.62:.1f}" ry="{height * 0.25:.1f}"
           fill="url(#glow)"/>
</svg>'''

    frame_x = layout["frame_x"]
    frame_y = layout["frame_y"]
    frame_w = layout["frame_width"]
    frame_h = layout["frame_height"]
    panel_x = layout["panel_x"]
    panel_y = layout["panel_y"]
    panel_w = layout["panel_width"]
    panel_h = layout["panel_height"]

    brand_enabled = bool(brand.get("watermark_enabled", True))
    brand_text = html.escape(
        str(brand.get("watermark_text") or "POKUPOST").strip()[:32]
    ) if brand_enabled else "NEWS UPDATE"

    title_lines = _news_title_lines(
        clip.get("title") or "NEWS UPDATE",
        maximum=max(18, round(width * 0.024)),
        max_lines=3,
    ) if design.get("headline_enabled", True) else ["NEWS UPDATE"]

    header_font = max(18, round(width * 0.036))
    small_font = max(12, round(width * 0.019))
    title_font = max(22, round(width * 0.047))
    line_height = round(title_font * 1.18)

    header_y = round(height * 0.085)
    ticker_y = round(height * 0.955)

    headline_svg = "".join(
        f'<text x="{panel_x + round(width * 0.045)}" '
        f'y="{panel_y + round(height * 0.105) + i * line_height}" '
        f'font-family="DejaVu Sans, sans-serif" font-size="{title_font}" '
        f'font-weight="bold" fill="#FFFFFF">{html.escape(line)}</text>'
        for i, line in enumerate(title_lines)
    )

    panel_svg = ""
    if design.get("lower_third_enabled", True):
        panel_label = "BREAKING NEWS"
        panel_svg = f'''
  <rect x="{panel_x}" y="{panel_y}" width="{panel_w}" height="{panel_h}"
        rx="7" fill="{accent}"/>
  <rect x="{panel_x}" y="{panel_y}" width="{panel_w}" height="{round(height * 0.045)}"
        rx="7" fill="#820D16" opacity=".68"/>
  <text x="{panel_x + round(width * 0.035)}"
        y="{panel_y + round(height * 0.031)}"
        font-family="DejaVu Sans, sans-serif" font-size="{small_font}"
        font-weight="bold" fill="#FFFFFF" letter-spacing="1.2">{panel_label}</text>
  {headline_svg}
'''

    ticker = html.escape(
        " ".join(str(
            clip.get("description") or clip.get("overlay_subtitle") or
            "WATCH • SHARE • FOLLOW"
        ).split())[:100]
    )

    overlay_svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg"
     width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <defs>
    <linearGradient id="frame" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#FFFFFF"/>
      <stop offset="1" stop-color="#C8E5FF"/>
    </linearGradient>
  </defs>

  <text x="{round(width * 0.065)}" y="{header_y}"
        font-family="DejaVu Sans, sans-serif" font-size="{header_font}"
        font-weight="bold" fill="#FFFFFF">{brand_text}</text>

  <rect x="{round(width * 0.70)}" y="{round(height * 0.045)}"
        width="{round(width * 0.24)}" height="{round(height * 0.055)}"
        rx="{round(width * 0.018)}" fill="{accent}"/>
  <text x="{round(width * 0.82)}" y="{round(height * 0.081)}"
        text-anchor="middle" font-family="DejaVu Sans, sans-serif"
        font-size="{small_font}" font-weight="bold"
        fill="#FFFFFF">UPDATES</text>

  <!-- White frame is transparent in the middle so the real video remains visible. -->
  <rect x="{frame_x}" y="{frame_y}" width="{frame_w}" height="{frame_h}"
        fill="none" stroke="url(#frame)" stroke-width="{max(8, round(width * 0.014))}"/>
  <rect x="{frame_x + 4}" y="{frame_y + 4}"
        width="{frame_w - 8}" height="{frame_h - 8}"
        fill="none" stroke="#FFFFFF" stroke-opacity=".30"
        stroke-width="{max(2, round(width * 0.003))}"/>

  {panel_svg}

  <rect x="0" y="{round(height * 0.925)}" width="{width}"
        height="{round(height * 0.075)}" fill="#080C16" opacity=".86"/>
  <text x="{round(width * 0.055)}" y="{ticker_y}"
        font-family="DejaVu Sans, sans-serif"
        font-size="{small_font}" font-weight="bold"
        fill="#FFFFFF">{ticker}</text>
</svg>'''

    output_path.parent.mkdir(parents=True, exist_ok=True)
    background_path = output_path.with_name(output_path.stem + "_background.png")

    cairosvg.svg2png(
        bytestring=background_svg.encode("utf-8"),
        write_to=str(background_path),
        output_width=width,
        output_height=height,
    )
    cairosvg.svg2png(
        bytestring=overlay_svg.encode("utf-8"),
        write_to=str(output_path),
        output_width=width,
        output_height=height,
    )

    return background_path, output_path
