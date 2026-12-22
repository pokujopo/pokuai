from __future__ import annotations

import argparse
import importlib.metadata
import os
import platform
import shutil
import sys



def _show_branding() -> None:
    """Print the PokuAI banner without assuming a UTF-8 console."""
    if os.getenv("POKUAI_NO_BANNER", "").strip().lower() in {"1", "true", "yes", "on"}:
        return

    unicode_lines = (
        "╭────────────────────────────────────────────────────────╮",
        "│ PokuAI · AI VIDEO ENGINE",
        "│ Developed by John Elius Ndunguru",
        "│ From ProgrammingTz",
        "│ Website: https://pokujopo.github.io/pokuai",
        "╰────────────────────────────────────────────────────────╯",
    )
    ascii_lines = (
        "+--------------------------------------------------------+",
        "| PokuAI - AI VIDEO ENGINE",
        "| Developed by John Elius Ndunguru",
        "| From ProgrammingTz",
        "| Website: https://pokujopo.github.io/pokuai",
        "+--------------------------------------------------------+",
    )

    stream = sys.stdout
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        "\n".join(unicode_lines).encode(encoding)
        lines = unicode_lines
    except (LookupError, UnicodeEncodeError):
        # Windows runners and older consoles may use cp1252/cp437. Keep the
        # branding visible with an ASCII-only banner instead of crashing CLI.
        lines = ascii_lines

    is_tty = bool(getattr(stream, "isatty", lambda: False)())
    use_color = is_tty and not os.getenv("NO_COLOR")
    cyan = "\033[96m" if use_color else ""
    reset = "\033[0m" if use_color else ""
    output = "\n".join(lines)
    try:
        stream.write(f"{cyan}{output}{reset}\n")
    except UnicodeEncodeError:
        # Defensive fallback for streams whose advertised encoding is wrong.
        ascii_output = "\n".join(ascii_lines)
        stream.write(f"{cyan}{ascii_output}{reset}\n")


def _version() -> str:
    try:
        return importlib.metadata.version("pokuai-engine")
    except importlib.metadata.PackageNotFoundError:
        from . import __version__
        return f"{__version__} (source checkout)"


def _doctor() -> int:
    from .config import Settings

    settings = Settings.from_env()
    print("PokuAI Doctor")
    print(f"Version: {_version()}")
    print(f"Platform: {platform.system()} {platform.machine()}")
    print(f"Python: {platform.python_version()}")
    failures = 0
    for label, binary in (("FFmpeg", settings.ffmpeg), ("FFprobe", settings.ffprobe)):
        found = shutil.which(binary)
        if found:
            print(f"[OK] {label}: {found}")
        else:
            print(f"[MISSING] {label}: {binary}")
            failures += 1
    for module in ("faster_whisper", "av", "cv2"):
        try:
            __import__(module)
            print(f"[OK] Python module: {module}")
        except Exception as exc:
            print(f"[MISSING] Python module: {module} ({exc})")
            failures += 1
    try:
        import cairosvg  # noqa: F401
        print("[OK] Optional SVG design rendering")
    except Exception:
        print("[OPTIONAL] SVG design rendering is not installed (install with: pip install '.[design]').")
    try:
        import mediapipe  # noqa: F401
        print("[OK] MediaPipe face tracking")
    except Exception as exc:
        print(f"[OPTIONAL] MediaPipe face tracking unavailable: {exc}")
        if platform.system() != "Darwin" or platform.machine().lower() != "x86_64":
            failures += 1
    print(f"Whisper device preference: {settings.whisper_device}")
    print(f"Whisper CPU threads: {settings.whisper_cpu_threads}")
    print(f"Whisper beam size: {settings.whisper_beam_size}")
    print(f"FFmpeg threads: {settings.ffmpeg_threads}")
    print(f"FFmpeg preset: {settings.ffmpeg_preset}")
    print(f"Storage: {settings.storage_driver}")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    # MCP STDIO uses stdout as a protocol stream: route before branding and update notices.
    if args and args[0] == "mcp":
        from .mcp_cli import main as mcp_main
        return mcp_main(args[1:])
    _show_branding()

    # Explicit update commands bypass the automatic notifier to avoid duplicate checks.
    if args and args[0] == "update-check":
        from .update_service import run_update_check
        return run_update_check(_version())
    if args and args[0] == "update":
        from .update_service import run_update
        return run_update(_version())

    # Check on ordinary CLI use. If offline, the local workflow continues normally.
    from .update_service import maybe_notify
    maybe_notify(_version())
    if args and args[0] == "smartcut":
        from .local_runner import main as run_smartcut
        return run_smartcut(args[1:])
    # Retain the old direct input form for scripts that used it.
    if args and args[0] == "--input":
        from .local_runner import main as run_smartcut
        return run_smartcut(args)
    if args and args[0] == "doctor":
        if len(args) != 1:
            raise SystemExit("pokuai doctor does not accept additional arguments")
        return _doctor()

    parser = argparse.ArgumentParser(
        prog="pokuai",
        description="PokuAI local-first video processing engine",
    )
    parser.add_argument("--version", action="version", version=f"PokuAI {_version()}")
    parser.parse_args(args)
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
