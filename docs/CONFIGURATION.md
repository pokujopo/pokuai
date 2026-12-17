# PokuAI configuration reference

PokuAI has two configuration surfaces:

- **CLI:** reads a per-user `.env` file and process environment variables.
- **Desktop Workbench:** exposes job settings in the graphical interface. Its optional Gemini key is stored using Electron `safeStorage`; it is not configured by editing the CLI `.env` file.

The CLI and Workbench can use the same SmartCut engine concepts, but do not assume every CLI environment variable is read by the packaged Desktop application.

## 1. CLI configuration file locations

The CLI loads the per-user `.env` file first, then checks the current working directory and project root. Existing process environment values take precedence because dotenv loading does not override them by default.

| Platform | Default path |
|---|---|
| Linux | `${XDG_CONFIG_HOME:-~/.config}/pokuai/.env` |
| Windows | `%APPDATA%\PokuAI\.env` |
| macOS | `~/Library/Application Support/PokuAI/.env` |

Set `POKUAI_CONFIG_DIR` to use a custom directory. Keep one configuration file per operating-system user. Do not commit real `.env` files.

## 2. CLI core local processing

| Variable | Example/default | Meaning |
|---|---|---|
| `POKUAI_STORAGE_DRIVER` | `local` | `local` or optional `b2` storage |
| `POKUAI_OUTPUT_DIR` | `./outputs` | Completed clip output directory |
| `SMARTCUT_WORKSPACE` | `./work/jobs` | Job workspaces and manifests |
| `SMARTCUT_WHISPER_MODEL` | `small` | Faster-Whisper model name |
| `SMARTCUT_OUTPUT_WIDTH` | `1080` | Default render width |
| `SMARTCUT_OUTPUT_HEIGHT` | `1920` | Default render height |
| `SMARTCUT_OUTPUT_FPS` | `30` | Render frame rate |
| `SMARTCUT_OUTPUT_CRF` | `20` | x264 constant-rate-factor target |
| `SMARTCUT_MIN_CLIP` | `25` | Minimum target clip seconds |
| `SMARTCUT_MAX_CLIP` | `45` | Maximum target clip seconds |
| `SMARTCUT_TARGET_CLIP` | `40` | Target clip seconds used by engine configuration |
| `SMARTCUT_MAX_CLIPS` | `5` | Configured maximum number of clips (clamped to 1–50) |
| `SMARTCUT_BRAND_LABEL` | `POKUAI` | Brand label in rendering configuration |
| `SMARTCUT_NORMALIZE_AUDIO` | `true` | Enable configured audio normalization |
| `SMARTCUT_AUDIO_FILTER` | `loudnorm=I=-16:TP=-1.5:LRA=11` | FFmpeg audio filter expression |
| `FFMPEG_BINARY` | `ffmpeg` | FFmpeg executable or full path |
| `FFPROBE_BINARY` | `ffprobe` | FFprobe executable or full path |
| `YTDLP_BINARY` | `yt-dlp` | yt-dlp executable or full path |
| `SMARTCUT_REQUEST_TIMEOUT` | `45` | Request timeout seconds (minimum 10) |
| `SMARTCUT_KEEP_FAILED_WORKDIRS` | `true` | Keep failed job work directories |

The CLI's `--clip-duration` and `--max-clips` options override the corresponding per-job values. Framing flags are per-job options and do not require a permanent `.env` change. Use `pokuai smartcut --help` for the installed CLI defaults and accepted ranges.

## 3. CLI SmartCut framing controls

| CLI option | Default | Meaning |
|---|---|---|
| `--facetrace` | Not enabled | Selects MediaPipe face-following `smart_fullscreen_crop` |
| `--blur`, `--brur` | Not enabled | Selects `original_blur_background`; `--brur` is an alias |
| `--clean-canvas` | Not enabled | Selects `clean_canvas` |
| `--split-screen` | Not enabled | Selects `split_screen` |
| `--podcast-cinematic` | Not enabled | Selects `podcast_cinematic` |
| `--framing-style` | Unset | Explicitly selects one of the five engine framing styles |
| `--aspect-ratio` | `9:16` | `9:16`, `1:1`, `4:5`, or `16:9` |
| `--framing` | `auto` | Base framing: `auto`, `crop`, `fit`, or `blur` |
| `--zoom` | `1.0` | Crop zoom, range 1.0–3.0 |
| `--crop-x` | `50` | Horizontal crop anchor, range 0–100 |
| `--crop-y` | `50` | Vertical crop anchor, range 0–100 |

Only one specialized style flag can be used per command. For example, `--facetrace` and `--blur` are mutually exclusive. Aspect ratio and crop controls can be used alongside a selected style.

## 4. CLI Whisper and FFmpeg resource controls

| Variable | `.env.example` value | Accepted/range |
|---|---:|---|
| `POKUAI_WHISPER_DEVICE` | `auto` | `auto`, `cpu`, `cuda` |
| `POKUAI_WHISPER_CPU_THREADS` | `3` | Integer 1–64 |
| `POKUAI_WHISPER_NUM_WORKERS` | `1` | Integer 1–8 |
| `POKUAI_WHISPER_BEAM_SIZE` | `3` | Integer 1–10 |
| `POKUAI_WHISPER_VAD_FILTER` | `true` | Boolean: true/false, 1/0, yes/no, on/off |
| `POKUAI_FFMPEG_THREADS` | `2` | Integer 1–64 |
| `POKUAI_FFMPEG_PRESET` | `veryfast` | `ultrafast`, `superfast`, `veryfast`, `faster`, `fast`, `medium`, `slow` |

## 5. Optional Gemini

### CLI

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | Empty | Enables Gemini-assisted selection/metadata where supported |
| `SMARTCUT_GEMINI_MODEL` | `gemini-3.8-flash` | Gemini model identifier |

Without a key, the current CLI pipeline can use local transcript-based fallback. An API key is optional for standalone local processing.

### Desktop Workbench

Workbench 0.1.4 provides a Settings interface for an optional Gemini API key. The Electron main process uses `safeStorage` to protect the saved key; the raw key is not returned to the renderer as a normal settings value. Protection depends on the host operating system's credential facilities. Linux may require an available and unlocked desktop keyring/secret service.

The Desktop key is managed by the application and is separate from the CLI `.env` file. Gemini-assisted operations require internet access and may send relevant transcript/metadata content to Google's Gemini service. Do not configure Gemini for confidential content unless such processing is permitted.

## 6. Optional Backblaze B2 (CLI integration)

| Variable | Meaning |
|---|---|
| `B2_ENDPOINT` | S3-compatible endpoint URL |
| `B2_REGION` | B2 region identifier |
| `B2_KEY_ID` | Application key ID |
| `B2_APPLICATION_KEY` | Secret application key |
| `SMARTCUT_B2_SOURCE_BUCKET` | Source bucket name |
| `SMARTCUT_B2_OUTPUT_BUCKET` | Output bucket name |

Install the optional B2 dependencies before selecting B2 storage. Keep credentials private and grant only the access required by the configured buckets. Local storage remains the default.

## 7. Optional legacy worker integration

The CLI configuration model retains these settings for an optional legacy Laravel worker integration:

- `LARAVEL_API_BASE_URL`
- `SMARTCUT_WORKER_TOKEN`
- `SMARTCUT_WORKER_ID`
- `SMARTCUT_POLL_INTERVAL`
- `SMARTCUT_HEARTBEAT_INTERVAL`

The normal standalone CLI and Desktop Workbench local workflow do not require a Laravel server or worker token.

## 8. CLI update service

| Variable | Default | Meaning |
|---|---|---|
| `POKUAI_UPDATE_MANIFEST_URL` | `https://pokujopo.github.io/pokuai/releases/latest.json` | HTTPS release manifest URL |
| `POKUAI_UPDATE_CHECK_INTERVAL_HOURS` | `24` | Successful check cache, constrained to 1–168 hours |
| `POKUAI_DISABLE_UPDATE_CHECK` | Unset | Set to `1`/`true` to disable update notices |
| `POKUAI_UPDATE_CHECK` | `enabled` | Set to `0`, `false`, `off`, or `disabled` to disable checks |
| `POKUAI_NO_BANNER` | Unset | Set to `1` to suppress the CLI banner |

The CLI updater validates HTTPS, the configured/official manifest host, an allowed official wheel URL, the `.whl` extension, and a 64-character SHA-256 checksum. Downloads are limited to 50 MiB. The default manifest is `https://pokujopo.github.io/pokuai/releases/latest.json`.

These variables configure the CLI updater, not Workbench installer updates. Workbench users install a newer desktop version from the GitHub Releases page.

## 9. Example CLI configuration

Start with the committed `.env.example` and edit only values you need. Do not put quotation marks around simple values unless they are required by the value itself. Restart the CLI command after changing the environment file.

Never commit `.env` files, API keys, B2 credentials, tokens, or other secrets.
