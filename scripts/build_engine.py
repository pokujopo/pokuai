from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DIST_ROOT = ROOT / "engine-dist"
ENGINE_DIR = DIST_ROOT / "pokuai-engine"

WORK_ROOT = ROOT / "build" / "pyinstaller-work"
SPEC_ROOT = ROOT / "build" / "pyinstaller-spec"

MODULES = [
    "smartcut",
    "faster_whisper",
    "ctranslate2",
    "av",
    "mediapipe",
    "onnxruntime",
    "google.genai",
    "PIL",
    "cv2",
    "tokenizers",
    "huggingface_hub",
    "pydantic",
]

METADATA = [
    "pokuai-engine",
    "yt-dlp",
    "faster-whisper",
    "mediapipe",
    "av",
    "google-genai",
    "Pillow",
    "requests",
    "python-dotenv",
]


def run(command, env=None):
    print("+", " ".join(map(str, command)), flush=True)
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def require_binary(name):
    found = shutil.which(name)

    if not found:
        raise SystemExit(
            f"Required executable not found: {name}. "
            "Install FFmpeg and FFprobe first."
        )

    return Path(found).resolve()


def main():
    try:
        import PyInstaller
    except ImportError:
        raise SystemExit(
            "Install PyInstaller using: "
            "python -m pip install 'pyinstaller>=6.22,<7'"
        )

    ffmpeg = require_binary("ffmpeg")
    ffprobe = require_binary("ffprobe")

    ytdlp_name = "yt-dlp.exe" if os.name == "nt" else "yt-dlp"
    ytdlp = shutil.which(ytdlp_name)

    if not ytdlp:
        raise SystemExit("yt-dlp executable not found on PATH.")

    deno = shutil.which("deno")

    suffix = ".exe" if os.name == "nt" else ""

    engine_entry = ROOT / "build_support" / "pokuai_engine_entry.py"
    ytdlp_entry = ROOT / "build_support" / "ytdlp_entry.py"

    for entry in (engine_entry, ytdlp_entry):
        if not entry.is_file():
            raise SystemExit(f"Missing build entry: {entry}")

    if ENGINE_DIR.exists():
        shutil.rmtree(ENGINE_DIR)

    DIST_ROOT.mkdir(parents=True, exist_ok=True)
    WORK_ROOT.mkdir(parents=True, exist_ok=True)
    SPEC_ROOT.mkdir(parents=True, exist_ok=True)

    common = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
    ]

    engine_command = common + [
        "--onedir",
        "--console",
        "--name",
        "pokuai-engine",
        "--distpath",
        str(DIST_ROOT),
        "--workpath",
        str(WORK_ROOT / "engine"),
        "--specpath",
        str(SPEC_ROOT),
        "--paths",
        str(ROOT),
    ]

    for module in MODULES:
        engine_command += ["--collect-all", module]

    for package in METADATA:
        engine_command += ["--copy-metadata", package]

    engine_command.append(str(engine_entry))

    run(engine_command)

    ENGINE_DIR.mkdir(parents=True, exist_ok=True)

    ytdlp_command = common + [
        "--onefile",
        "--console",
        "--name",
        "yt-dlp",
        "--distpath",
        str(ENGINE_DIR),
        "--workpath",
        str(WORK_ROOT / "ytdlp"),
        "--specpath",
        str(SPEC_ROOT),
        "--collect-all",
        "yt_dlp",
        "--copy-metadata",
        "yt-dlp",
        str(ytdlp_entry),
    ]

    run(ytdlp_command)

    shutil.copy2(ffmpeg, ENGINE_DIR / f"ffmpeg{suffix}")
    shutil.copy2(ffprobe, ENGINE_DIR / f"ffprobe{suffix}")

    if deno:
        shutil.copy2(
            Path(deno).resolve(),
            ENGINE_DIR / f"deno{suffix}",
        )
        print("[OK] Deno runtime bundled.")
    else:
        print("[NOTICE] Deno is absent; YouTube extraction may need a JS runtime.")

    if os.name != "nt":
        for binary in ENGINE_DIR.iterdir():
            if binary.is_file():
                binary.chmod(binary.stat().st_mode | 0o111)

    engine_exe = ENGINE_DIR / f"pokuai-engine{suffix}"
    ytdlp_exe = ENGINE_DIR / f"yt-dlp{suffix}"

    if not engine_exe.is_file() or not ytdlp_exe.is_file():
        raise SystemExit("Expected engine executables were not created.")

    env = os.environ.copy()

    env["PATH"] = (
        str(ENGINE_DIR) +
        os.pathsep +
        env.get("PATH", "")
    )

    env["POKUAI_NO_BANNER"] = "1"

    run([str(engine_exe), "--version"], env=env)
    run([str(engine_exe), "smartcut", "--help"], env=env)
    run([str(ytdlp_exe), "--version"], env=env)

    print("")
    print("[PASS] Engine bundle validation completed.")
    print(f"[OUTPUT] {ENGINE_DIR}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
