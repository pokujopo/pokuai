<!-- POKUAI_V025_RELEASE_DOCS -->
# PokuAI MCP Prompt Library — v0.2.5

Replace the sample URL or path. Keep the assistant on one MCP server and ask it to verify the job before reporting completion.

## One YouTube portrait clip with FaceTrace

```text
Use PokuAI MCP to process https://youtu.be/VIDEO_ID.
Create exactly 1 clip. Use 9:16 portrait and FaceTrace (`smart_fullscreen_crop`).
Enable captions with `bold_highlight`, keep original audio and enable the watermark.
Wait for the job to complete, list the clip and open its preview.
Report the actual job ID, clip duration, resolution and output path. Do not create duplicates.
```

## Multiple clips from a local file

```text
Use PokuAI MCP with /path/to/source.mp4.
Create up to 5 clips, 30 seconds each, aspect ratio 9:16.
Use `auto` framing and clean captions. Keep original audio.
Monitor the job until completion, then list all clips and their paths.
```

## Check and preview an existing job only

```text
Use PokuAI MCP only. Check JOB_ID with `pokuai_get_job_status`.
If completed, call `pokuai_list_clips` and preview CLIP_ID.
Do not call `pokuai_create_clips` and do not regenerate the video.
```

## Landscape clips

```text
Use PokuAI MCP to process VIDEO_URL. Create exactly 2 clips, 30–60 seconds each.
Use 16:9 aspect ratio, `auto` framing and the `clean` caption template.
Wait for completion, list both clips and preview them.
```

## Disable captions and watermark

```text
Use PokuAI MCP to process VIDEO_URL. Create exactly 1 clip, 45 seconds long.
Use 9:16, `smart_fullscreen_crop`, captions disabled and watermark disabled.
Keep the original audio, monitor completion and preview the result.
```
