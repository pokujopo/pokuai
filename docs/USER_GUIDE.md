# PokuAI user guide

PokuAI is a local-first AI video clipping and captioning command-line application. This guide covers the standalone CLI, not a hosted web-processing application.

## Terminal and command compatibility

PokuAI commands work from Windows PowerShell, Windows Command Prompt, macOS Terminal and Linux shells. For the most reliable copy/paste experience, run each command on one line.

When a command is intentionally split across lines, the continuation character depends on the shell:

- Bash (Linux/macOS/WSL): `\` at the end of the line.
- Windows PowerShell: backtick (`` ` ``) at the end of the line, with no trailing spaces.
- Windows Command Prompt (cmd.exe): `^` at the end of the line.

Never copy a Bash multi-line command containing `\` directly into PowerShell or Command Prompt.

## 1. Verify your installation

```bash
pokuai --version
pokuai doctor
```

`doctor` checks the installed version, Python runtime, FFmpeg/FFprobe, core Python modules, MediaPipe face tracking, and resource settings. SVG design rendering is optional; an `[OPTIONAL]` notice means the optional rendering extra is not installed, not that core SmartCut is broken.

## 2. Process a local video

Basic usage:

```bash
pokuai smartcut /path/to/video.mp4
```

The basic command is non-interactive. It uses the CLI and engine defaults; PokuAI does not open a framing questionnaire. Add a flag only when you want to override the corresponding setting.

Recommended controlled CPU example:

```bash
pokuai smartcut /path/to/video.mp4 \
  --whisper-model base \
  --whisper-device cpu \
  --whisper-threads 3 \
  --beam-size 3 \
  --ffmpeg-threads 2 \
  --ffmpeg-preset veryfast \
  --max-clips 2 \
  --caption-template clean \
  --output-dir ./outputs
```

Windows PowerShell:

```powershell
pokuai smartcut "$env:USERPROFILE\Videos\source.mp4" `
  --whisper-model base `
  --whisper-device cpu `
  --whisper-threads 3 `
  --beam-size 3 `
  --ffmpeg-threads 2 `
  --ffmpeg-preset veryfast `
  --max-clips 2 `
  --caption-template clean `
  --output-dir "$env:USERPROFILE\Videos\PokuAI-output"
```

The CLI expects a **local video file path**. The command's help and interface do not promise arbitrary YouTube URL input. Download or copy the source video locally first, then pass its local path to SmartCut.

## 3. Video framing, aspect ratios, and Face Tracking

### Default behavior

```bash
pokuai smartcut video.mp4
```

With no framing option, SmartCut uses the existing default framing behavior (`framing_style` remains unset and base `framing` defaults to `auto`). It does not ask the user interactive questions. Aspect ratio defaults to `9:16`.

### Face Tracking: full-frame crop without blurred background

```bash
pokuai smartcut video.mp4 --facetrace --aspect-ratio 9:16
```

`--facetrace` selects the `smart_fullscreen_crop` rendering style. MediaPipe analyzes face positions in each selected clip, and the renderer uses those positions to move the crop so the detected face is kept in view. The output fills the selected aspect-ratio frame by cropping the source; this mode does not create the blurred-background layout. If no face track is available for a clip, the renderer can use the configured crop anchor as its fallback positioning.

### Blurred background

```bash
pokuai smartcut video.mp4 --blur --aspect-ratio 9:16
# Legacy spelling is also accepted:
pokuai smartcut video.mp4 --brur --aspect-ratio 9:16
```

`--blur` and `--brur` select `original_blur_background`. This is a different rendering style from Face Tracking.

### Other framing styles

```bash
pokuai smartcut video.mp4 --clean-canvas
pokuai smartcut video.mp4 --split-screen
pokuai smartcut video.mp4 --podcast-cinematic --aspect-ratio 16:9
```

The corresponding engine styles are:

| User flag | Engine `framing_style` | Purpose |
|---|---|---|
| `--facetrace` | `smart_fullscreen_crop` | Face-following crop; fills the selected frame without adding a blurred background |
| `--blur` or `--brur` | `original_blur_background` | Original blurred-background layout |
| `--clean-canvas` | `clean_canvas` | Clean-canvas composition |
| `--split-screen` | `split_screen` | Split-screen composition |
| `--podcast-cinematic` | `podcast_cinematic` | Podcast-style cinematic composition |

You can select a style using its engine name instead of the shorthand flag:

```bash
pokuai smartcut video.mp4 --framing-style smart_fullscreen_crop
```

Accepted `--framing-style` values are `original_blur_background`, `smart_fullscreen_crop`, `clean_canvas`, `split_screen`, and `podcast_cinematic`.

**Choose only one specialized framing style per command.** The shorthand style flags and `--framing-style` share one mutually exclusive option group. For example, do not combine `--facetrace` and `--blur` in the same command.

### Aspect ratio

```bash
pokuai smartcut video.mp4 --aspect-ratio 9:16
pokuai smartcut video.mp4 --aspect-ratio 1:1
pokuai smartcut video.mp4 --aspect-ratio 4:5
pokuai smartcut video.mp4 --aspect-ratio 16:9
```

| Ratio | Typical layout |
|---|---|
| `9:16` | Vertical video: Shorts, Reels, TikTok |
| `1:1` | Square video |
| `4:5` | Portrait feed video |
| `16:9` | Landscape video |

The default is `9:16`. You can combine one aspect ratio with one framing style, for example `--facetrace --aspect-ratio 9:16`.

### Base framing and crop controls

```bash
pokuai smartcut video.mp4 --framing crop --zoom 1.2 --crop-x 45 --crop-y 50
```

| Option | Accepted values | Default | Meaning |
|---|---|---:|---|
| `--framing` | `auto`, `crop`, `fit`, `blur` | `auto` | Base framing behavior when no specialized style overrides it |
| `--zoom` | `1.0`–`3.0` | `1.0` | Crop zoom |
| `--crop-x` | `0`–`100` | `50` | Horizontal crop anchor |
| `--crop-y` | `0`–`100` | `50` | Vertical crop anchor |

The crop anchors are percentages. `50` is centered. These controls are per-command overrides and are also useful as fallback crop positioning if face analysis does not return a track.

## 4. Processing stages

A normal job reports progress stages such as starting/importing, transcribing, selecting highlights, rendering, uploading (when using remote storage), and completion. For local-file input, the source is read from the supplied path. The pipeline then:

1. Probes the media with FFmpeg/FFprobe.
2. Transcribes speech using Faster-Whisper.
3. Selects available speech highlights using the local fallback and optional Gemini integration.
4. Produces clip metadata from the available transcript; Gemini metadata generation is optional.
5. Resolves the output settings and, when `smart_fullscreen_crop` is selected, analyzes face positions for the selected clips.
6. Renders video and captions with FFmpeg.
7. Writes outputs and a job manifest to local storage by default.

The first Whisper model use requires a model download. The model is cached for subsequent runs.

## 5. Understand the output

After a successful run, the CLI prints:

- Job identifier.
- Source input path.
- Storage driver.
- Number of clips created.
- Manifest path.
- Output directory and each generated clip path when local storage is used.

Default values from `.env.example` are:

- Output directory: `./outputs`
- Workspace: `./work/jobs`
- Storage: `local`

The workspace holds job working data and manifests. The output directory holds completed media. Keep source videos and generated output outside the Git repository where possible.

The job manifest records the selected aspect ratio, framing behavior, framing style, design template, clip metadata, and output paths. This makes the chosen video framing visible in the job record.

## 6. CLI options

Get the definitive options for the installed version with:

```bash
pokuai smartcut --help
```

| Option | Purpose | Current default / accepted values |
|---|---|---|
| `VIDEO` | Required local source video | Local filesystem path |
| `--input` | Legacy input option | Prefer positional `VIDEO` |
| `--output-dir` | Completed clip directory | `POKUAI_OUTPUT_DIR`, default `./outputs` |
| `--workspace` | Job workspace | `SMARTCUT_WORKSPACE`, default `./work/jobs` |
| `--storage` | Output backend | `local` or `b2`; default local |
| `--whisper-model` | Faster-Whisper model | `.env` value or `small` |
| `--whisper-device` | Inference device | `auto`, `cpu`, `cuda` |
| `--whisper-threads` | Whisper CPU threads | `.env` value or computed default |
| `--beam-size` | Whisper decoding beam size | 1–10; configuration default 3 |
| `--ffmpeg-threads` | FFmpeg/filter threads | Configuration default 2 |
| `--ffmpeg-preset` | x264 speed/size preset | `ultrafast`, `superfast`, `veryfast`, `faster`, `fast`, `medium`, `slow` |
| `--clip-duration` | Target clip duration in seconds | CLI default 120; valid 15–600 |
| `--max-clips` | Maximum speech-highlight clips | CLI default 5; valid 1–50 |
| `--aspect-ratio` | Output frame ratio | `9:16`, `1:1`, `4:5`, `16:9`; default `9:16` |
| `--facetrace` | Face-following fullscreen crop | Off unless requested |
| `--blur`, `--brur` | Blurred-background framing style | Off unless requested; aliases |
| `--clean-canvas` | Clean-canvas framing style | Off unless requested |
| `--split-screen` | Split-screen framing style | Off unless requested |
| `--podcast-cinematic` | Podcast-cinematic framing style | Off unless requested |
| `--framing-style` | Explicit rendering style | The five engine style values above |
| `--framing` | Base framing behavior | `auto`, `crop`, `fit`, `blur`; default `auto` |
| `--zoom` | Crop zoom | 1.0–3.0; default 1.0 |
| `--crop-x`, `--crop-y` | Crop anchors | 0–100; default 50 each |
| `--design-template` | Optional overlay preset | `none`, `news_bulletin`, `news_interview`, `podcast_pro`, `tech_brief`, `creator_studio`, `documentary_pro`, `news_update` |
| `--caption-template` | Caption style | `classic`, `bold_highlight`, `clean`, `boxed`; default `bold_highlight` |
| `--no-captions` | Disable captions | Off by default |
| `--no-watermark` | Disable watermark | Off by default |
| `--watermark-text` | Watermark label | `POKUAI` |
| `--log-level` | Log verbosity | `DEBUG`, `INFO`, `WARNING`, `ERROR`; default `INFO` |

The exact installed CLI help is authoritative if this table and the command output differ.

## 7. Resource tuning

For a modest CPU machine, start with the `.env.example` values:

```env
POKUAI_WHISPER_DEVICE=auto
POKUAI_WHISPER_CPU_THREADS=3
POKUAI_WHISPER_NUM_WORKERS=1
POKUAI_WHISPER_BEAM_SIZE=3
POKUAI_WHISPER_VAD_FILTER=true
POKUAI_FFMPEG_THREADS=2
POKUAI_FFMPEG_PRESET=veryfast
```

For a CPU-only setup, set `POKUAI_WHISPER_DEVICE=cpu` or pass `--whisper-device cpu`. `auto` allows the runtime to choose. `cuda` requires a compatible CUDA environment; do not select it unless the installed drivers and runtime are compatible.

Faster presets generally prioritize render speed over compression efficiency. More CPU threads or workers can increase resource use. Face analysis and high-resolution rendering also add processing time. Increase settings gradually and compare output and runtime.

## 8. Optional Gemini assistance

Set `GEMINI_API_KEY` in the user `.env` to enable Gemini-assisted highlight selection/metadata where supported by the current pipeline. Without the key, PokuAI uses its local transcript-based fallback. This means the job can still complete, but the selection and metadata path is different.

Do not paste API keys into issue reports or public logs. Redact secrets before sharing diagnostics.

## 9. Optional B2 storage

PokuAI defaults to local storage. B2 is an optional S3-compatible adapter. Install `requirements-b2.txt` or the package's `b2` extra as appropriate for the checkout, set the B2 environment variables, verify bucket permissions, and then select `--storage b2` or configure `POKUAI_STORAGE_DRIVER=b2`.

Do not switch to B2 until the credentials, endpoint, region, and source/output buckets are provisioned. Never commit B2 keys.

## 10. Optional design overlays

Core installation does not include CairoSVG. Install the `[design]` extra only when the optional SVG design overlay rendering is needed. This is separate from the main video clipping, face-framing, and captioning pipeline.

## 11. Update commands

```bash
pokuai update-check
pokuai update
```

Normal CLI invocations also make a best-effort update check, cached for 24 hours after a successful check by default. An offline computer continues to run local commands. Set `POKUAI_DISABLE_UPDATE_CHECK=1` or `POKUAI_UPDATE_CHECK=disabled` to turn off checks.

The public update endpoint uses GitHub Pages for its manifest and GitHub Releases for its wheel. `pokuai update` is intended for normal installed releases, not editable developer checkouts. See [Release Process](RELEASE_PROCESS.md).

## 12. Job cancellation and safe operation

Use `Ctrl+C` to interrupt an active local job. The CLI reports interruption and returns an interrupt exit status. Avoid force-closing the machine while FFmpeg is writing output. Keep an independent copy of irreplaceable source media.

Only process video/audio you own or are authorized to use. Respect the rights and platform terms that apply to source material.

## Desktop Workbench

The graphical Windows/Linux application is documented separately so its controls are not confused with CLI flags. See the [PokuAI Workbench Desktop 0.1.4 user guide](DESKTOP_WORKBENCH.md) for installers, supported inputs, clip settings, framing choices, captions, watermark, Gemini key configuration, and troubleshooting.

Important distinction: the Desktop Workbench accepts a supported YouTube URL as well as local video input. The CLI examples in this document use local filesystem paths; do not assume the CLI accepts the same URL inputs as the desktop application.

<!-- POKUAI_CROSS_SHELL_COMMANDS_V1 -->
