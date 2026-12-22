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
    "mcp",
    "mcp_types",
    "anyio",
    "httpx2",
    "starlette",
    "sse_starlette",
    "uvicorn",
    "jsonschema",
    "jwt",
    "cryptography",
    "multipart",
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
    "mcp",
    "mcp-types",
    "anyio",
    "httpx2",
    "pydantic",
    "starlette",
    "sse-starlette",
    "uvicorn",
    "jsonschema",
    "PyJWT",
    "cryptography",
    "python-multipart",
]


def run(command, env=None):
    print("+", " ".join(map(str, command)), flush=True)
    subprocess.run(command, cwd=ROOT, env=env, check=True)


def _has_expected_version(candidate: Path, name: str) -> bool:
    try:
        result = subprocess.run(
            [str(candidate), "-version"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return False

    output = (result.stdout + "\n" + result.stderr).lower()
    return result.returncode == 0 and f"{name} version" in output[:1200]


def require_binary(name):
    """Find a runnable FFmpeg binary; reject small Chocolatey command shims."""
    suffix = ".exe" if os.name == "nt" else ""
    candidates = []

    # Explicit overrides are useful for CI and reproducible local builds.
    for env_name in (f"POKUAI_{name.upper()}_BINARY", f"{name.upper()}_BINARY"):
        value = os.environ.get(env_name, "").strip()
        if value:
            candidates.append(Path(value).expanduser())

    found = shutil.which(f"{name}{suffix}") or shutil.which(name)
    if found:
        candidates.append(Path(found))

    if os.name == "nt":
        choco_root = Path(
            os.environ.get("ChocolateyInstall", r"C:\ProgramData\chocolatey")
        )
        choco_lib = choco_root / "lib"
        if choco_lib.is_dir():
            # Chocolatey puts a small shim in chocolatey\bin. The real binary
            # lives under a package's tools directory and must be copied with DLLs.
            candidates.extend(
                candidate
                for candidate in choco_lib.rglob(f"{name}.exe")
                if candidate.is_file() and candidate.stat().st_size >= 1_000_000
            )

    unique = {}
    for candidate in candidates:
        try:
            resolved = candidate.resolve(strict=True)
            unique.setdefault(str(resolved).casefold(), resolved)
        except (OSError, RuntimeError):
            continue

    checked = []
    for candidate in unique.values():
        try:
            size = candidate.stat().st_size
        except OSError:
            continue

        # Reject small Windows launcher shims from Chocolatey, WinGet,
        # Scoop and other package managers. Only bundle real FFmpeg binaries.
        if os.name == "nt" and size < 1_000_000:
            print(
                f"[SKIP] Windows {name} candidate is too small "
                f"({size:,} bytes), likely a package-manager shim: {candidate}"
            )
            continue

        checked.append(candidate)
        if _has_expected_version(candidate, name):
            print(f"[OK] Real {name}: {candidate} ({size:,} bytes)")
            return candidate

    details = "; ".join(str(path) for path in checked[-5:]) or "no candidates found"
    raise SystemExit(
        f"A runnable {name}{suffix} binary was not found. "
        f"Refusing to package a Chocolatey shim. Candidates checked: {details}. "
        "Install the full FFmpeg package or set "
        f"POKUAI_{name.upper()}_BINARY to the real executable."
    )


def copy_media_tool(source: Path, destination: Path) -> None:
    shutil.copy2(source, destination)
    if os.name == "nt":
        # Shared Windows FFmpeg builds require their adjacent DLL runtime files.
        for dll in source.parent.glob("*.dll"):
            shutil.copy2(dll, ENGINE_DIR / dll.name)




def should_bundle_whisper_model(value: str | None = None) -> bool:
    """Return whether a release build should include the large Whisper model.

    Default is off to keep Workbench installers smaller. Set
    POKUAI_BUNDLE_WHISPER_MODEL=1 for offline/air-gapped bundles.
    """
    raw = (os.getenv("POKUAI_BUNDLE_WHISPER_MODEL", "0") if value is None else value).strip().lower()
    if raw not in {"1", "true", "yes", "on", "0", "false", "no", "off", ""}:
        raise ValueError("POKUAI_BUNDLE_WHISPER_MODEL must be 0/1, false/true, no/yes, or off/on.")
    return raw in {"1", "true", "yes", "on"}


def bundle_whisper_model():
    """Download and copy the Faster-Whisper Small model into the engine bundle."""
    from pathlib import Path
    import shutil
    from huggingface_hub import snapshot_download

    destination = ENGINE_DIR / "models" / "faster-whisper-small"
    destination.mkdir(parents=True, exist_ok=True)

    required_files = ("config.json", "model.bin", "tokenizer.json")
    optional_files = ("preprocessor_config.json",)
    snapshot = Path(snapshot_download(
        repo_id="Systran/faster-whisper-small",
        allow_patterns=list(required_files) + ["vocabulary.*"] + list(optional_files),
    ))

    missing = [name for name in required_files if not (snapshot / name).is_file()]
    vocabulary_files = sorted(
        item.name for item in snapshot.glob("vocabulary.*") if item.is_file()
    )
    if not vocabulary_files:
        raise SystemExit(
            "Faster-Whisper Small download is incomplete; expected vocabulary.* "
            "(for example vocabulary.txt)."
        )
    if missing:
        raise SystemExit(
            "Faster-Whisper Small download is incomplete; missing: " + ", ".join(missing)
        )

    # The upstream repository currently uses vocabulary.txt, not vocabulary.json.
    # Supporting vocabulary.* also remains compatible with alternate model revisions.
    bundle_files = required_files + tuple(vocabulary_files) + optional_files
    for name in bundle_files:
        source = snapshot / name
        if source.is_file():
            # copy2 follows Hugging Face cache symlinks and stores real files in the bundle.
            shutil.copy2(source, destination / name)

    model_file = destination / "model.bin"
    if not model_file.is_file() or model_file.stat().st_size < 100_000_000:
        raise SystemExit("Faster-Whisper Small model.bin is missing or unexpectedly small.")
    if not any((destination / name).is_file() for name in vocabulary_files):
        raise SystemExit("Faster-Whisper vocabulary file was not copied into the bundle.")

    print(
        "[OK] Faster-Whisper Small model bundled: "
        f"{model_file.stat().st_size:,} bytes; vocabulary={', '.join(vocabulary_files)}; "
        f"path={destination}"
    )
    return destination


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
    if not deno:
        raise SystemExit("Deno is required for release builds. Install Deno and retry.")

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

    if should_bundle_whisper_model():
        whisper_model_dir = bundle_whisper_model()
    else:
        whisper_model_dir = None
        print("[INFO] Faster-Whisper model is deferred until first transcription and cached locally.")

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
        "--collect-all",
        "yt_dlp_ejs",
        "--copy-metadata",
        "yt-dlp",
        "--copy-metadata",
        "yt-dlp-ejs",
        str(ytdlp_entry),
    ]

    run(ytdlp_command)

    copy_media_tool(ffmpeg, ENGINE_DIR / f"ffmpeg{suffix}")
    copy_media_tool(ffprobe, ENGINE_DIR / f"ffprobe{suffix}")

    if deno:
        deno_source = Path(deno).resolve()
        deno_destination = ENGINE_DIR / f"deno{suffix}"
        shutil.copy2(deno_source, deno_destination)
        deno_check = subprocess.run(
            [str(deno_destination), "--version"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if deno_check.returncode != 0:
            raise SystemExit("Bundled Deno failed its version check.")
        print("[OK] Deno runtime bundled: " + deno_check.stdout.splitlines()[0])
    else:
        print("[NOTICE] Deno is absent; YouTube full-format extraction may fail.")

    # Fail the release build if copied FFmpeg files are invalid or missing DLLs.
    for tool_name in ("ffmpeg", "ffprobe"):
        tool_path = ENGINE_DIR / f"{tool_name}{suffix}"
        if not _has_expected_version(tool_path, tool_name):
            raise SystemExit(f"Packaged {tool_name} failed its version check: {tool_path}")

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

    if whisper_model_dir is not None and (whisper_model_dir / "model.bin").is_file():
        env["SMARTCUT_WHISPER_MODEL"] = str(whisper_model_dir)
    else:
        # An empty override lets Settings fall back to the model name "small";
        # Faster-Whisper downloads it on the first transcription and caches it.
        env.pop("SMARTCUT_WHISPER_MODEL", None)

    env["POKUAI_NO_BANNER"] = "1"

    run([str(engine_exe), "--version"], env=env)
    run([str(engine_exe), "smartcut", "--help"], env=env)
    run([str(engine_exe), "doctor"], env=env)
    run([str(ytdlp_exe), "--version"], env=env)
    if deno:
        run([str(ENGINE_DIR / f"deno{suffix}"), "--version"], env=env)

    print("")
    print("[PASS] Engine bundle validation completed.")
    print(f"[OUTPUT] {ENGINE_DIR}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
