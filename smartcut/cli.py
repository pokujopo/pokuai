from __future__ import annotations

import argparse
import importlib.metadata
import os
import platform
import shutil
import sys



def _show_branding() -> None:
    """Show PokuAI attribution before each CLI command."""
    if os.getenv("POKUAI_NO_BANNER", "").strip().lower() in {"1", "true", "yes", "on"}:
        return

    use_color = (
        hasattr(sys.stdout, "isatty")
        and sys.stdout.isatty()
        and "NO_COLOR" not in os.environ
        and os.getenv("TERM", "") != "dumb"
    )
    if use_color:
        cyan, blue, yellow, magenta, bold, reset = (
            "\033[96m", "\033[94m", "\033[93m",
            "\033[95m", "\033[1m", "\033[0m"
        )
    else:
        cyan = blue = yellow = magenta = bold = reset = ""

    print(f"{cyan}╭────────────────────────────────────────────────────────╮{reset}")
    print(f"{cyan}│{reset} {bold}PokuAI{reset} {blue}· AI VIDEO ENGINE{reset}")
    print(f"{cyan}│{reset} Developed by {yellow}John Elius Ndunguru{reset}")
    print(f"{cyan}│{reset} From {magenta}ProgrammingTz{reset}")
    print(f"{cyan}│{reset} Website: {blue}https://pokuai.online{reset}")
    print(f"{cyan}╰────────────────────────────────────────────────────────╯{reset}")

def _version() -> str:
    try:
        return importlib.metadata.version("pokuai-engine")
    except importlib.metadata.PackageNotFoundError:
        return "0.2.1 (source checkout)"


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
