const byId = id => document.getElementById(id);

let selectedFile = null;
let outputDirectory = null;
let latestOutputDirectory = null;

function setRunning(value) {
  byId("startButton").hidden = value;
  byId("cancelButton").hidden = !value;
}

function setEngine(engine) {
  byId("engineDot").className =
    "status-dot" + (engine.ready ? " ready" : " bad");

  byId("engineStatus").textContent =
    engine.ready ? "Engine ready" : "Engine unavailable";

  byId("engineVersion").textContent =
    engine.ready
      ? (engine.version || "Local processing")
      : (engine.message || "Check Python setup").slice(0, 75);
}

function updateProgress(percent, stage) {
  const value = Math.max(0, Math.min(100, Number(percent) || 0));

  byId("progressBar").style.width = `${value}%`;
  byId("progressPercent").textContent = `${value}%`;
  byId("progressStage").textContent = stage || "Processing";
}

function showClipList(target, clips) {
  target.replaceChildren();

  for (const clip of clips) {
    const card = document.createElement("article");
    card.className = "clip-card";

    const title = document.createElement("strong");
    title.textContent = clip.title || "SmartCut clip";

    const caption = document.createElement("p");
    caption.textContent = clip.caption || "Caption ready for review.";

    const file = document.createElement("div");
    file.className = "clip-path";
    file.textContent = clip.path || "Output path unavailable";

    const date = document.createElement("small");
    date.textContent = clip.createdAt
      ? new Date(clip.createdAt).toLocaleString()
      : "";

    const open = document.createElement("button");
    open.className = "button quiet";
    open.type = "button";
    open.textContent = "Open clip";
    open.disabled = !clip.path;

    open.addEventListener("click", async () => {
      try {
        await window.pokuai.openPath(clip.path);
      } catch (error) {
        byId("logLine").textContent = error.message;
      }
    });

    card.append(title, caption, file, date, open);
    target.append(card);
  }
}

async function refreshDownloads() {
  const downloads = await window.pokuai.listDownloads();

  showClipList(byId("downloadsList"), downloads);
  byId("downloadsEmpty").hidden = downloads.length > 0;

  return downloads;
}

function switchView(view) {
  const downloads = view === "downloads";

  byId("smartcutView").hidden = downloads;
  byId("downloadsView").hidden = !downloads;
  byId("pageTitle").textContent = downloads ? "Downloads" : "SmartCut";

  document.querySelectorAll(".nav-item").forEach(button => {
    button.classList.toggle(
      "active",
      button.dataset.view === view
    );
  });

  if (downloads) {
    refreshDownloads().catch(error => {
      byId("logLine").textContent = error.message;
    });
  }
}

async function initialize() {
  const state = await window.pokuai.initialState();

  outputDirectory = state.outputDirectory;

  byId("outputPath").textContent = outputDirectory;
  byId("platformLabel").textContent = state.platform.toUpperCase();

  setEngine(state.engine);

  const savedDownloads = Array.isArray(state.downloads)
    ? state.downloads
    : [];

  showClipList(byId("downloadsList"), savedDownloads);
  byId("downloadsEmpty").hidden = savedDownloads.length > 0;

  window.pokuai.onJobEvent(async event => {
    if (event.type === "started") {
      setRunning(true);

      byId("resultsPanel").hidden = true;
      byId("progressStatus").textContent = "RUNNING";
      byId("logLine").textContent = event.message || "Starting...";

      updateProgress(1, "Preparing job");
    }

    else if (event.type === "progress") {
      updateProgress(event.percent, event.stage);
      byId("progressStatus").textContent = "RUNNING";
    }

    else if (event.type === "log") {
      byId("logLine").textContent = event.message;
    }

    else if (event.type === "complete") {
      setRunning(false);

      latestOutputDirectory = event.outputDirectory;

      updateProgress(100, event.message || "Completed");
      byId("progressStatus").textContent = "COMPLETE";

      byId("logLine").textContent = event.manifestPath
        ? `Manifest: ${event.manifestPath}`
        : "Processing completed.";

      byId("resultsPanel").hidden = false;

      showClipList(byId("clipsList"), event.clips || []);

      try {
        await refreshDownloads();
      } catch (error) {
        byId("logLine").textContent =
          "Clips completed, but history refresh failed: " + error.message;
      }
    }

    else if (event.type === "failed") {
      setRunning(false);

      byId("progressStatus").textContent = "FAILED";
      byId("progressStage").textContent = "SmartCut could not finish.";
      byId("logLine").textContent =
        event.message || "Unknown processing error.";
    }
  });
}

byId("chooseVideo").addEventListener("click", async () => {
  try {
    const file = await window.pokuai.selectVideo();

    if (!file) return;

    selectedFile = file;
    byId("youtubeUrl").value = "";

    byId("fileName").textContent = file.split(/[\\/]/).pop();
    byId("fileHint").textContent = file;

    byId("selectedFile").hidden = false;
    byId("selectedFile").textContent = `Selected: ${file}`;
  } catch (error) {
    byId("logLine").textContent = error.message;
  }
});

byId("youtubeUrl").addEventListener("input", () => {
  if (byId("youtubeUrl").value.trim()) {
    selectedFile = null;

    byId("fileName").textContent =
      "Choose a video from your device";

    byId("fileHint").textContent =
      "MP4, MOV, MKV, WEBM and more";

    byId("selectedFile").hidden = true;
  }
});

byId("chooseOutput").addEventListener("click", async () => {
  try {
    const folder = await window.pokuai.chooseOutput();

    if (!folder) return;

    outputDirectory = folder;
    byId("outputPath").textContent = folder;
  } catch (error) {
    byId("logLine").textContent = error.message;
  }
});

async function refreshGeminiKeyStatus() {
  const status = byId("geminiStatus");
  if (!status) return;
  try {
    const state = await window.pokuai.geminiStatus();
    if (!state.encryptionAvailable) {
      status.textContent = "Secure key storage is unavailable on this system.";
      return;
    }
    status.textContent = state.configured
      ? "Gemini API key is securely saved."
      : "No Gemini key saved. Local fallback is active.";
  } catch (error) {
    status.textContent = error.message || "Could not read Gemini key status.";
  }
}

byId("saveGeminiKey")?.addEventListener("click", async () => {
  const input = byId("geminiApiKey");
  const status = byId("geminiStatus");
  const key = input.value.trim();
  if (!key) {
    status.textContent = "Paste a Gemini API key first.";
    return;
  }
  try {
    await window.pokuai.saveGeminiApiKey(key);
    input.value = "";
    status.textContent = "Gemini API key securely saved.";
  } catch (error) {
    status.textContent = error.message || "Could not save Gemini API key.";
  }
});

byId("removeGeminiKey")?.addEventListener("click", async () => {
  const status = byId("geminiStatus");
  try {
    await window.pokuai.clearGeminiApiKey();
    byId("geminiApiKey").value = "";
    status.textContent = "Saved Gemini API key removed.";
  } catch (error) {
    status.textContent = error.message || "Could not remove Gemini API key.";
  }
});

void refreshGeminiKeyStatus();

byId("startButton").addEventListener("click", async () => {
  const input =
    byId("youtubeUrl").value.trim() || selectedFile;

  if (!input) {
    byId("logLine").textContent =
      "Choose a video or paste a YouTube link first.";
    return;
  }

  setRunning(true);

  byId("progressStatus").textContent = "STARTING";
  byId("resultsPanel").hidden = true;

  updateProgress(0, "Starting SmartCut");

  try {
    await window.pokuai.startSmartCut({
      input,
      outputDirectory,
      options: {
        maxClips: Number(byId("maxClips").value),
        clipDuration: Number(byId("clipDuration").value),
        aspectRatio: byId("aspectRatio").value,
        framingStyle: byId("framing").value,
        captionTemplate: byId("captionTemplate").value,
        captions: byId("captions").checked,
        watermark: byId("watermark").checked
      }
    });
  } catch (error) {
    setRunning(false);
    byId("progressStatus").textContent = "FAILED";
    byId("logLine").textContent = error.message;
  }
});

byId("cancelButton").addEventListener("click", async () => {
  try {
    await window.pokuai.cancelSmartCut();
    byId("logLine").textContent = "Cancellation requested...";
  } catch (error) {
    byId("logLine").textContent = error.message;
  }
});

byId("openOutput").addEventListener("click", async () => {
  if (!latestOutputDirectory) return;

  try {
    await window.pokuai.openPath(latestOutputDirectory);
  } catch (error) {
    byId("logLine").textContent = error.message;
  }
});

byId("backToSmartCut").addEventListener("click", () => {
  switchView("smartcut");
});

document.querySelectorAll(".nav-item").forEach(button => {
  button.addEventListener("click", () => {
    switchView(button.dataset.view);
  });
});

initialize().catch(error => {
  setEngine({
    ready: false,
    message: error.message
  });
});
