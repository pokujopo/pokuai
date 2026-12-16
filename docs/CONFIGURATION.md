# PokuAI configuration reference

PokuAI loads the per-user `.env` file first, then checks the current working directory and project root. Values already present in the process environment take precedence because dotenv loading does not override them by default.

## Configuration file locations

| Platform | Default path |
|---|---|
| Linux | `${XDG_CONFIG_HOME:-~/.config}/pokuai/.env` |
| Windows | `%APPDATA%\PokuAI\.env` |
| macOS | `~/Library/Application Support/PokuAI/.env` |

Set `POKUAI_CONFIG_DIR` to use a custom directory. Keep one configuration file per operating-system user. Do not commit real `.env` files.

## Core local processing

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

The CLI's `--clip-duration` and `--max-clips` options override the corresponding per-job values. Framing flags such as `--facetrace` and `--blur` are per-job CLI settings; they do not require a permanent `.env` change. Use `pokuai smartcut --help` for the installed CLI defaults and accepted ranges.

## SmartCut framing controls

These options are passed with each `pokuai smartcut VIDEO` command:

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

## Whisper and FFmpeg resource controls

| Variable | `.env.example` value | Accepted/range |
|---|---:|---|
| `POKUAI_WHISPER_DEVICE` | `auto` | `auto`, `cpu`, `cuda` |
| `POKUAI_WHISPER_CPU_THREADS` | `3` | Integer 1–64 |
| `POKUAI_WHISPER_NUM_WORKERS` | `1` | Integer 1–8 |
| `POKUAI_WHISPER_BEAM_SIZE` | `3` | Integer 1–10 |
| `POKUAI_WHISPER_VAD_FILTER` | `true` | Boolean: true/false, 1/0, yes/no, on/off |
| `POKUAI_FFMPEG_THREADS` | `2` | Integer 1–64 |
| `POKUAI_FFMPEG_PRESET` | `veryfast` | `ultrafast`, `superfast`, `veryfast`, `faster`, `fast`, `medium`, `slow` |

## Optional Gemini

| Variable | Default | Meaning |
|---|---|---|
| `GEMINI_API_KEY` | Empty | Enables Gemini-assisted selection/metadata where supported |
| `SMARTCUT_GEMINI_MODEL` | `gemini-3.8-flash` | Gemini model identifier |

If no key is provided, the current pipeline can use local transcript-based fallback. An API key is optional for standalone local processing.

## Optional Backblaze B2

| Variable | Meaning |
|---|---|
| `B2_ENDPOINT` | S3-compatible endpoint URL |
| `B2_REGION` | B2 region identifier |
| `B2_KEY_ID` | Application key ID |
| `B2_APPLICATION_KEY` | Secret application key |
| `SMARTCUT_B2_SOURCE_BUCKET` | Source bucket name |
| `SMARTCUT_B2_OUTPUT_BUCKET` | Output bucket name |

Install the optional B2 dependencies before selecting B2 storage. Keep credentials private and grant only the access required by the configured buckets.

## Optional legacy worker integration

The configuration model retains these settings for the optional legacy Laravel worker integration:

- `LARAVEL_API_BASE_URL`
- `SMARTCUT_WORKER_TOKEN`
- `SMARTCUT_WORKER_ID`
- `SMARTCUT_POLL_INTERVAL`
- `SMARTCUT_HEARTBEAT_INTERVAL`

The normal standalone CLI does not require a Laravel server or worker token.

## Update service

| Variable | Default | Meaning |
|---|---|---|
| `POKUAI_UPDATE_MANIFEST_URL` | `https://pokujopo.github.io/pokuai/releases/latest.json` | HTTPS release manifest URL |
| `POKUAI_UPDATE_CHECK_INTERVAL_HOURS` | `24` | Successful check cache, constrained to 1–168 hours |
| `POKUAI_DISABLE_UPDATE_CHECK` | Unset | Set to `1`/`true` to disable update notices |
| `POKUAI_UPDATE_CHECK` | `enabled` | Set to `0`, `false`, `off`, or `disabled` to disable checks |
| `POKUAI_NO_BANNER` | Unset | Set to `1` to suppress the CLI banner |

The updater validates HTTPS, the configured/official manifest host, an allowed wheel URL (the manifest host or the official `github.com/pokujopo/pokuai` GitHub Release asset path), the `.whl` extension, and a 64-character SHA-256 checksum. Downloads are limited to 50 MiB. The default manifest is `https://pokujopo.github.io/pokuai/releases/latest.json`.

## Example configuration

Start with the committed `.env.example` and edit only values you need. Do not put quotation marks around simple values unless they are required by the value itself. Restart the CLI command after changing the environment file.
