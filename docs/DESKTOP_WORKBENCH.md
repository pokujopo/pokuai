# PokuAI Workbench Desktop 0.1.5 — user guide

PokuAI Workbench is the graphical Windows/Linux desktop application for the PokuAI SmartCut engine. The 0.1.5 packages include a bundled Python engine, FFmpeg/FFprobe, yt-dlp, Deno, and the required Python media/ML modules. The large Faster-Whisper model is downloaded only when the first transcription job needs it, then cached locally. The packaged app is designed to run without a separately installed Python, Node.js, FFmpeg, or Deno environment.

The Workbench processes local source files and saves generated clips locally by default. YouTube URL input requires internet access to retrieve the source. Gemini assistance is optional.

## 1. Download and install

Use the [PokuAI GitHub Releases page](https://github.com/pokujopo/pokuai/releases) and choose the installer matching your operating system. Only files actually displayed on the release page are published downloads.

| Platform | Release asset | Installation |
|---|---|---|
| Windows x64 | `PokuAI-0.1.5-x64.exe` | Run the NSIS installer. It supports choosing an installation directory and creating shortcuts. |
| Linux x64 | `PokuAI-0.1.5-amd64.deb` | `sudo apt install ./PokuAI-0.1.5-amd64.deb` |
| Linux x64 | `PokuAI-0.1.5-x86_64.AppImage` | Make executable with `chmod +x`, then run it. |

AppImage example:

```bash
chmod +x PokuAI-0.1.5-x86_64.AppImage
./PokuAI-0.1.5-x86_64.AppImage
```

Debian/Ubuntu uninstall:

```bash
sudo apt remove pokuai-workbench
```

## 2. Start a SmartCut job

1. Open PokuAI Workbench.
2. Choose the source input. Use a local video file or a supported YouTube URL.
3. Select the clip and rendering settings described below.
4. Start the job.
5. Follow the progress shown in the application.
6. When processing completes, open the output location and review the generated clips.

Use videos that you own or are authorized to process. Respect copyright and the source platform's terms. YouTube extraction can fail for videos that are private, age-restricted, region-restricted, login-gated, DRM-protected, or otherwise unavailable to yt-dlp. A successful test on one URL does not guarantee every URL will work.

## 3. Clip settings

### Maximum clips

Choose how many clips the job may produce. The engine respects the requested cap. Selected clips are ordered chronologically in the final output rather than being presented in highlight-score order.

### Clip duration

Choose the target duration from the options shown in the app. The available control values in the 0.1.5 interface are 30, 45, 60, 90, 120, and 180 seconds. Actual rendered length can vary slightly because clip boundaries follow detected speech/highlight segments and media timing.

### Aspect ratio

| Ratio | Typical use |
|---|---|
| `9:16` | Vertical video for Shorts, Reels, and TikTok |
| `1:1` | Square video |
| `4:5` | Portrait feed video |
| `16:9` | Landscape video |

### Framing style

Choose one framing style for a job:

- **Face Tracking:** MediaPipe detects face position and follows the face with a fullscreen crop. It fills the selected frame by cropping and does not add a blurred background. Tracking quality depends on face visibility, lighting, camera movement, and source quality.
- **Blurred Background:** uses the source video with a blurred background layout.
- **Clean Canvas:** uses the clean-canvas composition.
- **Split Screen:** uses the split-screen composition.
- **Podcast Cinematic:** uses the podcast-style cinematic composition.

Face Tracking may fall back to configured crop positioning when a usable face track is unavailable. Inspect the resulting video, especially when the speaker moves out of view or multiple people appear.

### Captions

Captions can be enabled or disabled. When enabled, choose one of the caption templates displayed in the app. Transcription uses Faster-Whisper Small. The model is downloaded on the first transcription if it is not already cached, then reused locally. Caption timing and word availability can vary with speech clarity, background noise, language, and source audio quality.

### Watermark

The PokuAI watermark can be enabled or disabled for each job. The watermark toggle controls whether the rendered clips include the configured brand mark/text.

## 4. Gemini API key (optional)

A Gemini API key is optional. Without a key, the local transcript-based processing path remains available. When configured, Gemini can assist with supported highlight-selection and metadata tasks.

The Settings interface stores the key through Electron's OS-backed `safeStorage` facility; the raw key is not sent back to the renderer as a normal settings value. Availability and protection depend on the operating system's credential facilities. On Linux, a working desktop keyring/secret service may be required for secure storage.

Only enter a key you control. Do not share it in screenshots, logs, issue reports, or source control. Gemini-assisted operations require an internet connection and may send relevant transcript/metadata content to Google's Gemini service; do not use this option for confidential material unless permitted by your policies.

## 5. Website button

The PokuAI website control opens `https://pokujopo.github.io/pokuai/` in the computer's default external browser. It does not embed the website as a processing service inside the desktop application.

## 6. Processing and storage

- The packaged engine runs locally on the computer.
- Local input video is read from the selected path.
- Generated clips and job files are stored locally; choose or open the output directory shown by the application.
- The Faster-Whisper Small model is not bundled in the reduced 0.1.5 Workbench package. It downloads on first transcription and is cached for later jobs.
- YouTube URL input needs internet access to download the source.
- Gemini-assisted features need a user-provided API key and internet access; they are optional.

The application does not require a PokuAI-hosted processing account or a VPS for the normal local workflow.

## 7. Troubleshooting

### Application does not start on Linux

- For AppImage, confirm the executable bit is set (`chmod +x`).
- For Debian/Ubuntu, install the `.deb` with `apt` so declared dependencies are resolved.
- Confirm the Linux distribution provides the Electron shared libraries required by the package.
- On WSL, GUI launch depends on WSLg and host graphics support. Test on a native Linux desktop when diagnosing platform issues.

### SmartCut cannot read the source video

- Confirm the file exists and is readable.
- Try a common MP4/H.264 source to separate input codec issues from engine issues.
- For a URL, confirm it is public and accessible in a normal browser. Some platform restrictions cannot be bypassed by the application.

### YouTube download fails

- Verify internet connectivity and that the URL is supported and publicly accessible.
- Try again later if the source platform is temporarily rate-limiting requests.
- Login-gated, private, DRM-protected, or restricted videos may not be downloadable.

### Face Tracking does not keep the speaker centered

- Use footage where the face is visible and sufficiently well lit.
- Check the source framing and whether multiple faces compete for detection.
- Compare the result with Blurred Background or another framing style.
- Face tracking is automated and is not guaranteed to track every subject perfectly.

### Captions are missing or inaccurate

- Confirm captions are enabled.
- Check that the source audio is clear and speech is audible.
- Try a different source segment if speech is heavily overlapped by music/noise.
- Transcription quality depends on language, accent, noise, and recording quality.

### Gemini key cannot be saved

- Confirm the key is valid and that the OS credential service is available.
- On Linux, check that a desktop keyring/secret service is installed and unlocked.
- You can continue using the local processing path without Gemini.

### Collecting diagnostics

Record the Workbench version, operating system, input type, and the exact error message. Remove API keys, tokens, private URLs, and personal file paths before sharing logs. Do not share the source video unless you have permission to do so.

## 8. Version and updates

Workbench 0.1.5 is distributed as a versioned Windows installer, Linux AppImage, and Debian package when those assets are published. To update, download the newer Workbench installer from the [GitHub Releases page](https://github.com/pokujopo/pokuai/releases) and install it. The CLI `pokuai update` command updates the separate CLI package and does not update the Workbench desktop application.
