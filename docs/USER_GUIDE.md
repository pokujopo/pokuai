# PokuAI user guide

PokuAI is a local-first AI video clipping and captioning command-line application. This guide covers the current standalone CLI, not a hosted web application.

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

The CLI expects a **local video file path**. This command's help and interface do not promise arbitrary YouTube URL input.

## 3. Processing stages

A normal job reports progress stages such as starting, downloading/importing, transcribing, selecting highlights, rendering, and completion. For local-file input, the source is read from the supplied local path. The pipeline then:

1. Probes the media with FFmpeg/FFprobe.
2. Transcribes speech using Faster-Whisper.
3. Selects available speech highlights using the local fallback and optional Gemini integration.
4. Produces clip metadata from the available transcript; Gemini metadata generation is optional.
5. Renders video and captions with FFmpeg.
6. Writes outputs and a job manifest to local storage by default.

The first Whisper model use requires a model download. The model is cached for subsequent runs.

## 4. Understand the output

After a successful run, the CLI prints:

- Job identifier.
- Source input path.
- Storage driver.
- Number of clips created.
- Manifest path.
- Output directory and each generated clip path when local storage is used.

Default values from the example configuration are:

- Output directory: `./outputs`
- Workspace: `./work/jobs`
- Storage: `local`

The workspace holds job working data and manifests. The output directory holds completed media. Keep source videos and generated output outside the Git repository where possible.

## 5. CLI options

Get the definitive options for the installed version with:

```bash
pokuai smartcut --help
```

| Option | Purpose | Current default / accepted values |
|---|---|---|
| `VIDEO` | Required local source video | Local filesystem path |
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
| `--design-template` | Optional overlay preset | `none`, `news_bulletin`, `news_interview`, `podcast_pro`, `tech_brief`, `creator_studio`, `documentary_pro`, `news_update` |
| `--caption-template` | Caption style | `classic`, `bold_highlight`, `clean`, `boxed`; default `bold_highlight` |
| `--no-captions` | Disable captions | Off by default |
| `--no-watermark` | Disable watermark | Off by default |
| `--watermark-text` | Watermark label | `POKUAI` |
| `--log-level` | Log verbosity | `DEBUG`, `INFO`, `WARNING`, `ERROR`; default `INFO` |

The exact installed CLI help is authoritative if this table and the command output differ.

## 6. Resource tuning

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

Faster presets generally prioritize render speed over compression efficiency. More CPU threads or workers can increase resource use. Increase settings gradually and compare output and runtime.

## 7. Optional Gemini assistance

Set `GEMINI_API_KEY` in the user `.env` to enable Gemini-assisted highlight selection/metadata where supported by the current pipeline. Without the key, PokuAI logs a warning and uses its local transcript-based fallback. This means the job can still complete, but the selection and metadata path is different.

Do not paste API keys into issue reports or public logs. Redact secrets before sharing diagnostics.

## 8. Optional B2 storage

PokuAI defaults to local storage. B2 is an optional S3-compatible adapter. Install `requirements-b2.txt` or the package's `b2` extra as appropriate for the checkout, set the B2 environment variables, verify bucket permissions, and then select `--storage b2` or configure `POKUAI_STORAGE_DRIVER=b2`.

Do not switch to B2 until the credentials, endpoint, region, and source/output buckets are provisioned. Never commit B2 keys.

## 9. Optional design overlays

Core installation does not include CairoSVG. Install the `[design]` extra only when the optional SVG design overlay rendering is needed. This is separate from the main video clipping and captioning pipeline.

## 10. Update commands

```bash
pokuai update-check
pokuai update
```

Normal CLI invocations also make a best-effort update check, cached for 24 hours after a successful check by default. An offline computer continues to run local commands. Set `POKUAI_DISABLE_UPDATE_CHECK=1` or `POKUAI_UPDATE_CHECK=disabled` to turn off checks.

The public update endpoint is not active until the release manifest and its matching wheel are deployed to `pokuai.online`. `pokuai update` is intended for normal installed releases, not editable developer checkouts.

## 11. Job cancellation and safe operation

Use `Ctrl+C` to interrupt an active local job. The CLI reports interruption and returns an interrupt exit status. Avoid force-closing the machine while FFmpeg is writing output. Keep an independent copy of irreplaceable source media.

Only process video/audio you own or are authorized to use. Respect the rights and platform terms that apply to source material.
