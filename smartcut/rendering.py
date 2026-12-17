from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from .config import Settings
from .face_tracking import detect_face_track, coordinate_expression
from .svg_templates import (
    create_news_update_assets,
    create_template_overlay,
    news_update_layout,
)

log = logging.getLogger(__name__)


OUTPUT_PRESETS = {
    "9:16": (1080, 1920),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
    "16:9": (1920, 1080),
}



def resolve_output_settings(raw: dict | None, settings: Settings) -> dict:
    """Validate dimensions, legacy framing, visual style and crop controls."""
    if raw is None:
        width = int(settings.output_width)
        height = int(settings.output_height)
        aspect_ratio = (
            "9:16" if (width, height) == (1080, 1920) else "custom"
        )
        framing = "auto"
        framing_style = None
        zoom = 1.0
        crop_x = 50.0
        crop_y = 50.0
    else:
        if not isinstance(raw, dict):
            raise ValueError("SmartCut output_settings must be an object.")

        aspect_ratio = raw.get("aspect_ratio", "9:16")
        framing = raw.get("framing", "auto")
        framing_style = raw.get("framing_style")

        if aspect_ratio in OUTPUT_PRESETS:
            width, height = OUTPUT_PRESETS[aspect_ratio]
            if "width" in raw and raw["width"] != width:
                raise ValueError("Preset width does not match its aspect ratio.")
            if "height" in raw and raw["height"] != height:
                raise ValueError("Preset height does not match its aspect ratio.")
        elif aspect_ratio == "custom":
            width = raw.get("width")
            height = raw.get("height")

            if (
                isinstance(width, bool)
                or not isinstance(width, int)
                or isinstance(height, bool)
                or not isinstance(height, int)
            ):
                raise ValueError("Custom output requires integer width and height.")

            if not (480 <= width <= 3840 and 480 <= height <= 3840):
                raise ValueError("Custom dimensions must be between 480 and 3840.")
            if width % 2 or height % 2:
                raise ValueError("Custom dimensions must be even numbers.")
            if width * height > 8294400:
                raise ValueError("Custom output exceeds the 8.3 megapixel limit.")

            ratio = width / height
            if not 0.25 <= ratio <= 4.0:
                raise ValueError("Custom aspect ratio is outside supported limits.")
        else:
            raise ValueError("Unsupported SmartCut aspect ratio.")

        zoom = raw.get("zoom", 1.0)
        crop_x = raw.get("crop_x", 50.0)
        crop_y = raw.get("crop_y", 50.0)

    if framing not in {"auto", "crop", "fit", "blur"}:
        raise ValueError("Unsupported SmartCut framing mode.")

    allowed_styles = {
        "original_blur_background",
        "smart_fullscreen_crop",
        "clean_canvas",
        "split_screen",
        "podcast_cinematic",
    }
    if framing_style is not None and framing_style not in allowed_styles:
        raise ValueError("Unsupported SmartCut framing style.")

    for name, value, minimum, maximum in (
        ("zoom", zoom, 1.0, 3.0),
        ("crop_x", crop_x, 0.0, 100.0),
        ("crop_y", crop_y, 0.0, 100.0),
    ):
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not minimum <= float(value) <= maximum
        ):
            raise ValueError(f"Output {name} is outside supported limits.")

    if width <= 0 or height <= 0 or width % 2 or height % 2:
        raise ValueError("Output dimensions must be positive even numbers.")

    return {
        "aspect_ratio": aspect_ratio,
        "width": int(width),
        "height": int(height),
        "framing": framing,
        "framing_style": framing_style,
        "zoom": float(zoom),
        "crop_x": float(crop_x),
        "crop_y": float(crop_y),
    }


def format_ass_time(seconds: float) -> str:
    total_cs = max(0, round(seconds * 100))
    hours, remainder = divmod(total_cs, 360000)
    minutes, remainder = divmod(remainder, 6000)
    secs, centiseconds = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"


def format_srt_time(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    secs, ms = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def clean_ass_text(text: str) -> str:
    return (
        str(text).strip().upper()
        .replace("\\", r"\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def wrap_title(text: str, max_chars: int = 26, max_lines: int = 2) -> list[str]:
    words = str(text).strip().split()
    lines: list[str] = []
    current = ""
    for word in words:
        proposed = (current + " " + word).strip()
        if len(proposed) > max_chars and current:
            lines.append(current)
            current = word
        else:
            current = proposed
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        if len(lines[-1]) > max_chars - 3:
            lines[-1] = lines[-1][:max_chars - 3]
        lines[-1] += "..."
    return lines


def make_word_groups(words: list[dict], max_words: int = 4, max_chars: int = 28):
    group: list[dict] = []
    char_count = 0
    for word in words:
        word_text = word["text"]
        if group and (len(group) >= max_words or char_count + len(word_text) + 1 > max_chars):
            yield group
            group = []
            char_count = 0
        group.append(word)
        char_count += len(word_text) + 1
    if group:
        yield group



def create_ass_file(
    path: Path,
    clip: dict,
    all_words: list[dict],
    settings: Settings,
    output_settings: dict | None = None,
    editing_settings: dict | None = None,
    design_settings: dict | None = None,
    brand_settings: dict | None = None,
) -> None:
    clip_start = clip["start_seconds"]
    clip_end = clip["end_seconds"]
    clip_duration = clip_end - clip_start

    clip_words = [
        {
            "start": max(word["start"], clip_start),
            "end": min(word["end"], clip_end),
            "text": word["text"],
        }
        for word in all_words
        if word["end"] > clip_start and word["start"] < clip_end
    ]

    output = output_settings or {
        "width": settings.output_width,
        "height": settings.output_height,
    }
    editing = editing_settings or {}
    design = design_settings or {}
    brand = brand_settings or {}

    design_template = design.get("template", "none")
    allowed_designs = {
        "none", "news_bulletin", "news_interview",
        "podcast_pro", "tech_brief", "creator_studio",
        "documentary_pro", "news_update",
    }
    if design_template not in allowed_designs:
        raise ValueError("Unsupported professional design template.")

    watermark_enabled = brand.get("watermark_enabled", True)
    watermark_text = str(brand.get("watermark_text", "POKUPOST")).strip()[:48]
    watermark_position = brand.get("watermark_position", "top_right")
    watermark_size = brand.get("watermark_size", "small")
    watermark_opacity = float(brand.get("watermark_opacity", 0.82))

    if not 0.15 <= watermark_opacity <= 1.0:
        raise ValueError("Watermark opacity is outside supported limits.")

    if watermark_position not in {
        "top_left", "top_right", "bottom_left", "bottom_right"
    }:
        raise ValueError("Unsupported watermark position.")

    if watermark_size not in {"small", "medium", "large"}:
        raise ValueError("Unsupported watermark size.")

    width = int(output["width"])
    height = int(output["height"])

    captions_enabled = editing.get("captions_enabled", True)
    template = editing.get("caption_template", "bold_highlight")
    position = editing.get("caption_position", "bottom")
    size = editing.get("caption_size", "medium")

    def ass_color(value: str, opacity: float = 1.0) -> str:
        value = str(value).lstrip("#")
        if len(value) != 6 or any(
            char not in "0123456789abcdefABCDEF" for char in value
        ):
            value = "FFFFFF"
        red, green, blue = value[:2], value[2:4], value[4:6]
        transparency = round((1.0 - max(0.0, min(1.0, opacity))) * 255)
        return f"&H{transparency:02X}{blue}{green}{red}"

    text_color = ass_color(editing.get("text_color", "#FFFFFF"))
    highlight_color = ass_color(editing.get("highlight_color", "#F59E0B"))

    scale = min(width, height) / 1080
    size_multiplier = {"small": 0.78, "medium": 1.0, "large": 1.25}[size]
    caption_font = max(20, round(66 * scale * size_multiplier))
    hook_font = max(24, round(62 * scale))
    brand_size_multiplier = {"small": 1.0, "medium": 1.35, "large": 1.7}[watermark_size]
    brand_font = max(14, round(22 * scale * brand_size_multiplier))
    graphic_title_font = max(23, round(42 * scale))
    graphic_meta_font = max(13, round(19 * scale))

    design_accent = str(design.get("accent_color", "#F59E0B"))
    design_primary = str(design.get("primary_color", "#101827"))
    design_text = str(design.get("text_color", "#FFFFFF"))
    brand_color = ass_color(design_text, watermark_opacity)
    graphic_text_color = ass_color(design_text)
    graphic_meta_color = ass_color(design_accent)

    brand_alignment = {
        "top_left": 7,
        "top_right": 9,
        "bottom_left": 1,
        "bottom_right": 3,
    }[watermark_position]

    margin_lr = max(24, round(width * 70 / 1080))
    caption_alignment = {"top": 8, "center": 5, "bottom": 2}[position]
    caption_margin = (
        max(40, round(height * 0.12))
        if position == "top"
        else (
            max(0, round(height * 0.50))
            if position == "center"
            else max(40, round(height * 470 / 1920))
        )
    )
    hook_margin = max(30, round(height * 190 / 1920))
    brand_margin = max(20, round(height * 65 / 1920))
    max_title_chars = max(18, int(width / (caption_font * 0.63)))

    style_options = {
        "bold_highlight": (1, 5, 2, "&H78000000"),
        "classic": (1, 4, 1, "&H78000000"),
        "clean": (1, 2, 1, "&H00000000"),
        "boxed": (3, 12, 0, "&HA0000000"),
    }
    border_style, outline, shadow, back_color = style_options[template]

    with path.open("w", encoding="utf-8") as handle:
        handle.write(
            f"[Script Info]\nScriptType: v4.00+\n"
            f"PlayResX: {width}\nPlayResY: {height}\nWrapStyle: 2\n\n"
        )
        handle.write(
            "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,"
            "SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,"
            "StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,"
            "Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
        )
        handle.write(
            f"Style: Default,Liberation Sans,{caption_font},"
            f"{text_color},{highlight_color},&H00080808,{back_color},"
            f"-1,0,0,0,100,100,0,0,{border_style},{outline},{shadow},"
            f"{caption_alignment},{margin_lr},{margin_lr},{caption_margin},1\n"
        )
        handle.write(
            f"Style: Hook,Liberation Sans,{hook_font},"
            "&H00FFFFFF,&H0000FFFF,&H00080808,&HCC101010,"
            f"-1,0,0,0,100,100,0,0,3,13,0,8,{margin_lr},{margin_lr},"
            f"{hook_margin},1\n"
        )
        handle.write(
            f"Style: Brand,Liberation Sans,{brand_font},"
            f"{brand_color},{brand_color},&H00101010,&HA0000000,"
            f"-1,0,0,0,100,100,0,0,3,7,0,{brand_alignment},"
            f"{margin_lr},{margin_lr},{brand_margin},1\n"
        )
        handle.write(
            f"Style: GraphicTitle,Liberation Sans,{graphic_title_font},"
            f"{graphic_text_color},{graphic_text_color},&H00080808,&H00000000,"
            f"-1,0,0,0,100,100,0,0,1,3,1,7,{margin_lr},{margin_lr},0,1\n"
        )
        handle.write(
            f"Style: GraphicMeta,Liberation Sans,{graphic_meta_font},"
            f"{graphic_meta_color},{graphic_meta_color},&H00080808,&H00000000,"
            f"-1,0,0,0,100,100,1,0,1,1,0,7,{margin_lr},{margin_lr},0,1\n"
        )
        handle.write(
            "Style: GraphicShape,Liberation Sans,1,"
            "&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
            "0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1\n\n"
        )
        handle.write(
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,"
            "MarginV,Effect,Text\n"
        )

        def write_rectangle(
            x: int, y: int, rect_width: int, rect_height: int,
            color: str, opacity: float = 1.0,
        ) -> None:
            transparency = round((1.0 - max(0.0, min(1.0, opacity))) * 255)
            handle.write(
                f"Dialogue: 3,0:00:00.00,{format_ass_time(clip_duration)},"
                "GraphicShape,,0,0,0,,"
                f"{{\\an7\\pos(0,0)\\bord0\\shad0\\1c{ass_color(color)}"
                f"\\1a&H{transparency:02X}&\\p1}}"
                f"m {x} {y} l {x + rect_width} {y} "
                f"l {x + rect_width} {y + rect_height} "
                f"l {x} {y + rect_height}{{\\p0}}\n"
            )

        def write_graphic_text(
            layer: int, style_name: str, x: int, y: int, value: str,
        ) -> None:
            handle.write(
                f"Dialogue: {layer},0:00:00.00,{format_ass_time(clip_duration)},"
                f"{style_name},,0,0,0,,"
                f"{{\\an7\\pos({x},{y})}}{value}\n"
            )
        if watermark_enabled and watermark_text and design_template == "none":
            handle.write(
                f"Dialogue: 2,0:00:00.00,{format_ass_time(clip_duration)},"
                "Brand,,0,0,0,,"
                f"{{\\c{brand_color}}}{clean_ass_text(watermark_text)}\n"
            )

        if design_template != "none" and design.get("legacy_ass_template", False):
            meta_labels = {
                "news_bulletin": "NEWS BULLETIN",
                "news_interview": "NEWS INTERVIEW",
                "podcast_pro": "PODCAST PRO",
                "tech_brief": "TECH BRIEF",
                "creator_studio": "CREATOR ORIGINAL",
                "documentary_pro": "DOCUMENTARY FILM",
            }
            panel_height = max(135, round(height * 0.145))
            panel_y = height - panel_height - max(45, round(height * 0.05))
            panel_x = margin_lr
            panel_width = width - (2 * margin_lr)

            if design_template == "news_bulletin":
                panel_x = 0
                panel_width = width

            if design.get("lower_third_enabled", True):
                write_rectangle(
                    panel_x, panel_y, panel_width, panel_height,
                    design_primary, 0.92,
                )

                if design_template == "news_bulletin":
                    write_rectangle(panel_x, panel_y, panel_width, 9, design_accent)
                    write_rectangle(panel_x, panel_y, 12, panel_height, design_accent)
                elif design_template == "news_interview":
                    write_rectangle(panel_x, panel_y, panel_width, 7, design_accent)
                elif design_template == "podcast_pro":
                    write_rectangle(panel_x, panel_y, 8, panel_height, design_accent)
                elif design_template == "tech_brief":
                    write_rectangle(panel_x, panel_y, 7, panel_height, design_accent)
                    write_rectangle(panel_x, panel_y, round(panel_width * 0.38), 5, design_accent)
                elif design_template == "creator_studio":
                    write_rectangle(
                        panel_x + 22, panel_y + panel_height - 8,
                        round(panel_width * 0.32), 5, design_accent,
                    )
                elif design_template == "documentary_pro":
                    write_rectangle(
                        panel_x, panel_y, 7, panel_height, design_accent,
                    )

            text_x = panel_x + max(24, round(width * 0.055))
            meta_y = panel_y + max(17, round(height * 0.018))
            title_y = panel_y + max(52, round(height * 0.045))

            if design.get("headline_enabled", True):
                write_graphic_text(
                    4, "GraphicMeta", text_x, meta_y,
                    clean_ass_text(meta_labels[design_template]),
                )

                title_lines = wrap_title(
                    clip.get("title", "FEATURED MOMENT"),
                    max(14, int((panel_width - 2 * (text_x - panel_x)) / (graphic_title_font * 0.62))),
                    2,
                )
                graphic_title = r"\N".join(
                    clean_ass_text(line) for line in title_lines
                )
                if graphic_title:
                    write_graphic_text(
                        4, "GraphicTitle", text_x, title_y, graphic_title,
                    )

        title_lines = wrap_title(
            clip.get("title", "PODCAST HIGHLIGHT"),
            max_title_chars,
            2,
        )
        title = r"\N".join(clean_ass_text(line) for line in title_lines)
        if title and design_template == "none":
            handle.write(
                f"Dialogue: 1,0:00:00.00,{format_ass_time(min(3.5, clip_duration))},"
                f"Hook,,0,0,0,,{title}\n"
            )

        if captions_enabled:
            for group in make_word_groups(
                clip_words,
                max_words=4,
                max_chars=28,
            ):
                event_start = group[0]["start"] - clip_start
                event_end = group[-1]["end"] - clip_start
                if event_end <= event_start:
                    continue

                tokens = []
                for index, word in enumerate(group):
                    if index + 1 < len(group):
                        word_duration = max(
                            0.01,
                            group[index + 1]["start"] - word["start"],
                        )
                    else:
                        word_duration = max(
                            0.01,
                            word["end"] - word["start"],
                        )

                    duration_cs = max(1, round(word_duration * 100))
                    clean_word = clean_ass_text(word["text"])

                    if template in {"bold_highlight", "classic"}:
                        tokens.append(
                            "{\\kf" + str(duration_cs) + "}" + clean_word
                        )
                    else:
                        tokens.append(clean_word)

                handle.write(
                    f"Dialogue: 0,{format_ass_time(event_start)},"
                    f"{format_ass_time(event_end)},Default,,0,0,0,,"
                    + " ".join(tokens)
                    + "\n"
                )


def _build_ass_filter_path(ass_path: Path) -> str:
    """Return an FFmpeg ASS filter with a correctly escaped filename.

    FFmpeg filter options use ':' as an option separator. On Windows this
    otherwise splits the drive letter (for example C:/...) and FFmpeg then
    misreads the remainder as the original_size option.
    """
    filter_path = ass_path.resolve().as_posix()
    filter_path = filter_path.replace(":", r"\:")
    filter_path = filter_path.replace("'", r"\'")
    return f"ass=filename='{filter_path}'"


def build_video_filter(
    video_info: dict,
    ass_path: Path,
    settings: Settings,
    output_settings: dict | None = None,
    face_track: list[tuple[float, float, float]] | None = None,
    svg_overlay: bool = False,
) -> str:
    output = output_settings or {
        "width": settings.output_width,
        "height": settings.output_height,
        "framing": "auto",
    }

    target_width = int(output["width"])
    target_height = int(output["height"])
    framing_style = output.get("framing_style")
    framing = output.get("framing", "auto")

    zoom = float(output.get("zoom", 1.0))
    crop_x = float(output.get("crop_x", 50.0)) / 100.0
    crop_y = float(output.get("crop_y", 50.0)) / 100.0

    zoom_expr = f"{zoom:.4f}"
    crop_x_expr = f"{crop_x:.4f}"
    crop_y_expr = f"{crop_y:.4f}"

    source_width = int(video_info["width"])
    source_height = int(video_info["height"])
    if source_width <= 0 or source_height <= 0:
        raise ValueError("Source video dimensions are invalid.")

    source_ratio = source_width / source_height
    target_ratio = target_width / target_height

    dimensions = f"{target_width}:{target_height}"
    ass_filter = _build_ass_filter_path(ass_path)

    zoom_scale = (
        f"scale=ceil(iw*{zoom_expr}/2)*2:"
        f"ceil(ih*{zoom_expr}/2)*2"
    )

    if svg_overlay:
        final_filters = (
            f"setsar=1,fps={settings.output_fps}[video_base];"
            "[1:v]format=rgba,setpts=PTS-STARTPTS[template_src];"
            "[video_base][template_src]"
            "overlay=0:0:format=auto:shortest=1[video_template];"
            f"[video_template]{ass_filter},format=yuv420p[vout]"
        )
    else:
        final_filters = (
            f"setsar=1,fps={settings.output_fps},"
            f"{ass_filter},format=yuv420p[vout]"
        )

    # Original blur-background look.
    if framing_style == "original_blur_background":
        framing = "blur"

    # AI face-following fullscreen crop.
    elif framing_style == "smart_fullscreen_crop":
        if face_track:
            face_x = coordinate_expression(face_track, "x")
            face_y = coordinate_expression(face_track, "y")

            crop_x_filter = (
                f"max(0,min(iw-ow,({face_x})*iw-ow/2))"
            )
            # Keep the face slightly above the vertical centre.
            crop_y_filter = (
                f"max(0,min(ih-oh,({face_y})*ih-oh*0.38))"
            )
        else:
            # Manual centre-position fallback if no face is detected.
            crop_x_filter = f"(iw-ow)*{crop_x_expr}"
            crop_y_filter = f"(ih-oh)*{crop_y_expr}"

        return (
            f"[0:v]scale={dimensions}:force_original_aspect_ratio=increase,"
            f"{zoom_scale},"
            f"crop={dimensions}:x='{crop_x_filter}':"
            f"y='{crop_y_filter}',{final_filters}"
        )

    # Fit the full source onto a clean dark canvas.
    elif framing_style == "clean_canvas":
        return (
            f"[0:v]scale={dimensions}:"
            "force_original_aspect_ratio=decrease:"
            "force_divisible_by=2,"
            f"pad={dimensions}:(ow-iw)/2:(oh-ih)/2:color=0x0B1015,"
            f"{zoom_scale},"
            f"crop={dimensions}:x='(iw-ow)*{crop_x_expr}':"
            f"y='(ih-oh)*{crop_y_expr}',{final_filters}"
        )

    # Two views of the same source: close crop + complete frame.
    elif framing_style == "split_screen":
        # Two panels fill the entire output canvas.
        # One is a close crop; the other preserves the full source view.
        if target_ratio <= 1.0:
            top_height = max(2, (target_height // 2) // 2 * 2)
            bottom_height = target_height - top_height

            return (
                "[0:v]split=2[split_top_src][split_bottom_src];"
                f"[split_top_src]scale={target_width}:{top_height}:"
                "force_original_aspect_ratio=increase,"
                f"{zoom_scale},"
                f"crop={target_width}:{top_height}:"
                "(iw-ow)/2:(ih-oh)/2[split_top];"
                f"[split_bottom_src]scale={target_width}:{bottom_height}:"
                "force_original_aspect_ratio=decrease:"
                "force_divisible_by=2,"
                f"pad={target_width}:{bottom_height}:"
                "(ow-iw)/2:(oh-ih)/2:color=0x0B1015[split_bottom];"
                "[split_top][split_bottom]vstack=inputs=2,"
                f"{final_filters}"
            )

        left_width = max(2, (target_width // 2) // 2 * 2)
        right_width = target_width - left_width

        return (
            "[0:v]split=2[split_left_src][split_right_src];"
            f"[split_left_src]scale={left_width}:{target_height}:"
            "force_original_aspect_ratio=increase,"
            f"{zoom_scale},"
            f"crop={left_width}:{target_height}:"
            "(iw-ow)/2:(ih-oh)/2[split_left];"
            f"[split_right_src]scale={right_width}:{target_height}:"
            "force_original_aspect_ratio=decrease:"
            "force_divisible_by=2,"
            f"pad={right_width}:{target_height}:"
            "(ow-iw)/2:(oh-ih)/2:color=0x0B1015[split_right];"
            "[split_left][split_right]hstack=inputs=2,"
            f"{final_filters}"
        )

    elif framing_style == "podcast_cinematic":
        return (
            f"[0:v]scale={dimensions}:force_original_aspect_ratio=increase,"
            f"{zoom_scale},"
            f"crop={dimensions}:x='(iw-ow)*{crop_x_expr}':"
            f"y='(ih-oh)*{crop_y_expr}',"
            "eq=contrast=1.08:saturation=1.12:brightness=-0.015,"
            f"{final_filters}"
        )

    elif framing_style is not None:
        raise ValueError(
            f"Unsupported video framing style: {framing_style}"
        )

    # Keep support for jobs created with the old framing settings.
    if framing == "auto":
        difference = abs(source_ratio - target_ratio) / target_ratio
        same_portrait_family = (
            source_ratio <= 0.80 and target_ratio <= 0.80
        )
        framing = (
            "crop"
            if difference <= 0.12 or same_portrait_family
            else "blur"
        )

    if framing == "crop":
        return (
            f"[0:v]scale={dimensions}:force_original_aspect_ratio=increase,"
            f"{zoom_scale},"
            f"crop={dimensions}:x='(iw-ow)*{crop_x_expr}':"
            f"y='(ih-oh)*{crop_y_expr}',{final_filters}"
        )

    if framing == "fit":
        return (
            f"[0:v]scale={dimensions}:force_original_aspect_ratio=decrease:"
            "force_divisible_by=2,"
            f"pad={dimensions}:(ow-iw)/2:(oh-ih)/2:color=black,"
            f"{zoom_scale},"
            f"crop={dimensions}:x='(iw-ow)*{crop_x_expr}':"
            f"y='(ih-oh)*{crop_y_expr}',{final_filters}"
        )

    if framing == "blur":
        return (
            "[0:v]split=2[bgsrc][fgsrc];"
            f"[bgsrc]scale={dimensions}:force_original_aspect_ratio=increase,"
            f"crop={dimensions},boxblur=24:3,eq=brightness=-0.06:"
            "saturation=0.85[bg];"
            f"[fgsrc]scale={dimensions}:force_original_aspect_ratio=decrease:"
            "force_divisible_by=2,"
            f"{zoom_scale},setsar=1[fg];"
            f"[bg][fg]overlay=x='(W-w)*{crop_x_expr}':"
            f"y='(H-h)*{crop_y_expr}',{final_filters}"
        )

    raise ValueError(f"Unsupported video framing mode: {framing}")




def build_news_update_filter(
    ass_path: Path,
    settings: Settings,
    output_settings: dict,
    has_audio: bool,
) -> str:
    """Compose blue background, moving source video, waveform and news graphics."""
    width = int(output_settings["width"])
    height = int(output_settings["height"])
    layout = news_update_layout(width, height)

    video_x = layout["video_x"]
    video_y = layout["video_y"]
    video_w = layout["video_width"]
    video_h = layout["video_height"]

    fps = int(settings.output_fps)
    dimensions = f"{width}:{height}"
    ass_filter = _build_ass_filter_path(ass_path)

    filters = [
        f"[1:v]scale={dimensions}:flags=lanczos,setsar=1[news_bg]",
        (
            f"[0:v]setpts=PTS-STARTPTS,fps={fps},"
            f"scale={video_w}:{video_h}:"
            "force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={video_w}:{video_h}:(ow-iw)/2:(oh-ih)/2:"
            "color=0x080C16,setsar=1[news_clip]"
        ),
        (
            f"[news_bg][news_clip]overlay={video_x}:{video_y}:"
            "shortest=1[news_video]"
        ),
    ]

    current = "news_video"

    if has_audio:
        wave_w = layout["wave_width"]
        wave_h = layout["wave_height"]
        wave_x = layout["wave_x"]
        wave_y = layout["wave_y"]

        filters.extend([
            (
                f"[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo,"
                f"showwaves=s={wave_w}x{wave_h}:mode=cline:"
                f"colors=white:scale=sqrt:rate={fps},"
                "format=rgba,colorkey=0x000000:0.12:0.04[news_wave]"
            ),
            (
                f"[{current}][news_wave]overlay={wave_x}:{wave_y}:"
                "format=auto[news_with_wave]"
            ),
        ])
        current = "news_with_wave"

    filters.extend([
        f"[{current}][2:v]overlay=0:0:format=auto[news_graphics]",
        f"[news_graphics]{ass_filter},format=yuv420p[vout]",
    ])

    return ";".join(filters)



def render_clip(
    source: Path,
    clip: dict,
    index: int,
    all_words: list[dict],
    video_info: dict,
    output_dir: Path,
    settings: Settings,
    output_settings: dict | None = None,
    editing_settings: dict | None = None,
    design_settings: dict | None = None,
    brand_settings: dict | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    ass_path = output_dir / f"captions_{index:03d}.ass"
    output_path = output_dir / f"shorts_kipande_{index:03d}.mp4"
    output_settings = output_settings or {
        'width': settings.output_width,
        'height': settings.output_height,
        'framing': 'auto',
    }

    design = design_settings or {}
    brand = brand_settings or {}
    template_id = design.get("template", "none")
    template_overlay_path = None
    template_background_path = None

    if template_id == "news_update":
        template_overlay_path = (
            output_dir / f"news_update_overlay_{index:03d}.png"
        )
        template_background_path, template_overlay_path = create_news_update_assets(
            clip=clip,
            brand_settings=brand,
            output_path=template_overlay_path,
            width=int(output_settings["width"]),
            height=int(output_settings["height"]),
            design_settings=design,
        )

        log.info(
            "SmartCut clip %s: News Update composition prepared at %sx%s.",
            index,
            output_settings["width"],
            output_settings["height"],
        )

    elif template_id not in {"none", "", None}:
        template_overlay_path = (
            output_dir / f"template_overlay_{index:03d}.png"
        )
        create_template_overlay(
            template_id=template_id,
            clip=clip,
            brand_settings=brand,
            output_path=template_overlay_path,
            width=int(output_settings["width"]),
            height=int(output_settings["height"]),
            design_settings=design,
        )

        log.info(
            "SmartCut clip %s: SVG template '%s' prepared at %sx%s.",
            index,
            template_id,
            output_settings["width"],
            output_settings["height"],
        )

    create_ass_file(
        ass_path, clip, all_words, settings, output_settings,
        editing_settings, design_settings, brand_settings,
    )
    start = clip["start_seconds"]
    duration = clip["end_seconds"] - start
    face_track = None

    if output_settings.get("framing_style") == "smart_fullscreen_crop":
        log.info(
            "SmartCut clip %s: analyzing faces for Smart Fullscreen Crop.",
            index,
        )
        face_track = detect_face_track(source, start, duration)
        log.info(
            "SmartCut clip %s: detected %s face-position samples.",
            index,
            len(face_track),
        )

    if template_id == "news_update":
        filter_complex = build_news_update_filter(
            ass_path=ass_path,
            settings=settings,
            output_settings=output_settings,
            has_audio=bool(video_info.get("has_audio")),
        )
    else:
        filter_complex = build_video_filter(
            video_info,
            ass_path,
            settings,
            output_settings,
            face_track,
            svg_overlay=template_overlay_path is not None,
        )
    command = [
        settings.ffmpeg,
        "-hide_banner", "-loglevel", "error", "-y",
        "-filter_complex_threads", str(settings.ffmpeg_threads),
        "-ss", f"{start:.3f}",
        "-i", str(source),
    ]

    if template_background_path is not None:
        command.extend([
            "-loop", "1",
            "-framerate", str(settings.output_fps),
            "-i", str(template_background_path),
        ])

    if template_overlay_path is not None:
        command.extend([
            "-loop", "1",
            "-framerate", str(settings.output_fps),
            "-i", str(template_overlay_path),
        ])

    command.extend([
        "-t", f"{duration:.3f}",
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "0:a?",
        "-c:v", "libx264",
        "-threads", str(settings.ffmpeg_threads),
        "-preset", settings.ffmpeg_preset,
        "-crf", str(settings.output_crf),
        "-pix_fmt", "yuv420p",
        "-r", str(settings.output_fps),
    ])
    if video_info["has_audio"]:
        command.extend(["-c:a", "aac", "-b:a", "160k"])
        if settings.normalize_audio:
            command.extend(["-af", settings.audio_filter])
    else:
        command.append("-an")
    command.extend(["-movflags", "+faststart", str(output_path)])

    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            errors="replace",
        )
        if result.returncode != 0:
            raise RuntimeError(
                f"FFmpeg render failed for clip {index}: {(result.stderr or '')[-6000:]}"
            )
        if not output_path.exists() or output_path.stat().st_size <= 0:
            raise RuntimeError(f"FFmpeg produced an empty output for clip {index}.")
        return output_path
    finally:
        if ass_path.exists():
            ass_path.unlink()
        if template_overlay_path and template_overlay_path.exists():
            template_overlay_path.unlink()
        if template_background_path and template_background_path.exists():
            template_background_path.unlink()
