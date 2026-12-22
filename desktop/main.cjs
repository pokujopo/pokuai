const {
  app,
  BrowserWindow,
  dialog,
  ipcMain,
  shell,
  safeStorage
} = require("electron");

const {
  spawn,
  spawnSync
} = require("node:child_process");

const fs = require("node:fs");
const path = require("node:path");

const projectRoot = path.resolve(__dirname, "..");

let mainWindow = null;
let activeChild = null;
let activeJobId = null;
let lastOutputDirectory = null;

function geminiApiKeyPath() {
  return path.join(app.getPath("userData"), "gemini-api-key.enc");
}

async function geminiEncryptionAvailable() {
  if (typeof safeStorage.isAsyncEncryptionAvailable !== "function") return false;
  if (!(await safeStorage.isAsyncEncryptionAvailable())) return false;
  if (process.platform === "linux" && typeof safeStorage.getSelectedStorageBackend === "function") {
    const backend = safeStorage.getSelectedStorageBackend();
    if (backend === "basic_text" || backend === "unknown") return false;
  }
  return true;
}

async function readGeminiApiKey() {
  const keyPath = geminiApiKeyPath();
  if (!fs.existsSync(keyPath)) return "";
  if (!(await geminiEncryptionAvailable())) {
    throw new Error("Secure storage is unavailable. Configure a system password manager and try again.");
  }
  const encrypted = fs.readFileSync(keyPath);
  const decrypted = await safeStorage.decryptStringAsync(encrypted);
  if (!decrypted || typeof decrypted.result !== "string") {
    throw new Error("The saved Gemini API key could not be decrypted.");
  }
  if (decrypted.shouldReEncrypt) {
    const refreshed = await safeStorage.encryptStringAsync(decrypted.result);
    fs.writeFileSync(keyPath, refreshed);
  }
  return decrypted.result;
}

async function saveGeminiApiKey(value) {
  if (typeof value !== "string") {
    throw new Error("Gemini API key must be text.");
  }
  const key = value.trim();
  if (!key) throw new Error("Paste a Gemini API key or use Remove saved key.");
  if (key.length > 2048) throw new Error("Gemini API key is too long.");
  if (!(await geminiEncryptionAvailable())) {
    throw new Error("Secure storage is unavailable on this system; the key was not saved.");
  }

  const keyPath = geminiApiKeyPath();
  fs.mkdirSync(path.dirname(keyPath), { recursive: true });
  const encrypted = await safeStorage.encryptStringAsync(key);
  fs.writeFileSync(keyPath, encrypted);
  return { configured: true };
}

function clearGeminiApiKey() {
  const keyPath = geminiApiKeyPath();
  if (fs.existsSync(keyPath)) fs.rmSync(keyPath, { force: true });
  return { configured: false };
}

// External links are opened by the operating system browser, never in an app child window.
app.on("web-contents-created", (_event, contents) => {
  contents.setWindowOpenHandler(({ url }) => {
    try {
      const target = new URL(url);
      const allowedHosts = new Set(["pokuai.online", "www.pokuai.online", "pokujopo.github.io"]);
      if (target.protocol === "https:" && allowedHosts.has(target.hostname.toLowerCase())) {
        void shell.openExternal(target.toString()).catch(() => {});
      }
    } catch {
      // Invalid or non-HTTPS external destinations remain blocked.
    }
    return { action: "deny" };
  });
});

function downloadHistoryPath() {
  return path.join(app.getPath("userData"), "clip-history.json");
}

function readDownloadHistory() {
  try {
    const rows = JSON.parse(
      fs.readFileSync(downloadHistoryPath(), "utf8")
    );

    if (!Array.isArray(rows)) return [];

    return rows.filter(item => {
      if (!item || typeof item.path !== "string") return false;

      try {
        return fs.existsSync(item.path) &&
          fs.statSync(item.path).isFile();
      } catch {
        return false;
      }
    });
  } catch {
    return [];
  }
}

function saveDownloadHistory(clips, jobId) {
  const createdAt = new Date().toISOString();

  const fresh = clips
    .filter(clip => typeof clip.path === "string" && clip.path.trim())
    .map((clip, index) => {
      const filePath = path.resolve(clip.path);

      if (!fs.existsSync(filePath) || !fs.statSync(filePath).isFile()) {
        return null;
      }

      return {
        id: clip.clipId || `${jobId || "job"}-${index + 1}`,
        jobId: jobId || null,
        title: clip.title || `SmartCut clip ${index + 1}`,
        caption: clip.caption || "",
        path: filePath,
        createdAt
      };
    })
    .filter(Boolean);

  if (!fresh.length) return;

  const existing = readDownloadHistory();
  const seen = new Set();

  const combined = [...fresh, ...existing].filter(item => {
    const key = path.resolve(item.path);
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  }).slice(0, 300);

  const destination = downloadHistoryPath();
  const temporary = `${destination}.tmp`;

  fs.mkdirSync(path.dirname(destination), { recursive: true });
  fs.writeFileSync(
    temporary,
    JSON.stringify(combined, null, 2),
    "utf8"
  );
  fs.renameSync(temporary, destination);
}

function outputDirectory() {
  return path.join(app.getPath("videos"), "PokuAI");
}

function workspaceDirectory() {
  return path.join(app.getPath("userData"), "work");
}

function emit(type, payload = {}) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(
      "pokuai:job-event",
      { type, ...payload }
    );
  }
}

function pythonCommand() {
  if (process.env.POKUAI_PYTHON) {
    return process.env.POKUAI_PYTHON;
  }

  const candidates = process.platform === "win32"
    ? [
        path.join(projectRoot, ".venv", "Scripts", "python.exe"),
        "python"
      ]
    : [
        path.join(projectRoot, ".venv", "bin", "python"),
        "python3"
      ];

  for (const candidate of candidates) {
    if (candidate.includes(path.sep) && fs.existsSync(candidate)) {
      return candidate;
    }

    if (!candidate.includes(path.sep)) {
      return candidate;
    }
  }

  return candidates[candidates.length - 1];
}

function engineLaunch() {
  if (app.isPackaged) {
    const executable = process.platform === "win32"
      ? "pokuai-engine.exe"
      : "pokuai-engine";

    const bundledEngine = path.join(
      process.resourcesPath,
      "pokuai-engine",
      executable
    );

    if (!fs.existsSync(bundledEngine)) {
      throw new Error(
        "PokuAI engine is missing from this installer. " +
        "Rebuild the package with the bundled engine."
      );
    }

    return {
      command: bundledEngine,
      prefix: ["smartcut"],
      engineDir: path.dirname(bundledEngine)
    };
  }

  const command = pythonCommand();

  return {
    command,
    prefix: ["-m", "smartcut.local_runner"],
    engineDir: command.includes(path.sep)
      ? path.dirname(command)
      : ""
  };
}

function engineEnv(launch) {
  return {
    ...process.env,
    PATH: [
      launch.engineDir,
      process.env.PATH || ""
    ].filter(Boolean).join(path.delimiter),
    PYTHONPATH: [
      projectRoot,
      process.env.PYTHONPATH || ""
    ].filter(Boolean).join(path.delimiter),
    PYTHONUNBUFFERED: "1",
    POKUAI_NO_BANNER: "1",
    POKUAI_STORAGE_DRIVER: "local",
    SMARTCUT_WHISPER_MODEL: app.isPackaged
      ? (
          fs.existsSync(path.join(launch.engineDir, "models", "faster-whisper-small", "model.bin"))
            ? path.join(launch.engineDir, "models", "faster-whisper-small")
            : ""
        )
      : (process.env.SMARTCUT_WHISPER_MODEL || "")
  };
}

function engineStatus() {
  try {
    const launch = engineLaunch();

    // Run a real dependency check in packaged mode, not only --version.
    const checkArgs = app.isPackaged
      ? ["doctor"]
      : [
          "-c",
          "import smartcut.local_runner; print('PokuAI SmartCut source available')"
        ];

    const check = spawnSync(
      launch.command,
      checkArgs,
      {
        cwd: app.isPackaged ? app.getPath('userData') : projectRoot,
        encoding: "utf8",
        timeout: app.isPackaged ? 45000 : 20000,
        env: engineEnv(launch)
      }
    );

    if (check.error) {
      return {
        ready: false,
        message: check.error.message
      };
    }

    if (check.status !== 0) {
      return {
        ready: false,
        message: (
          check.stderr ||
          check.stdout ||
          "Engine dependencies are unavailable."
        ).trim().slice(-1000)
      };
    }

    const detectedVersion = String(check.stdout || "").match(/^Version:\s*(.+)$/m);
    return {
      ready: true,
      version: app.isPackaged
        ? `PokuAI ${detectedVersion?.[1] || "engine ready"}`
        : "PokuAI SmartCut source"
    };
  } catch (error) {
    return {
      ready: false,
      message: error.message
    };
  }
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 940,
    minWidth: 900,
    minHeight: 650,
    backgroundColor: "#090d0a",
    title: "PokuAI Workbench",

    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true
    }
  });

  mainWindow.loadFile(
    path.join(__dirname, "index.html")
  );

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

function validYouTubeURL(value) {
  try {
    const parsed = new URL(value);

    const hosts = new Set([
      "youtube.com",
      "www.youtube.com",
      "m.youtube.com",
      "music.youtube.com",
      "youtu.be"
    ]);

    return (
      parsed.protocol === "https:" &&
      hosts.has(parsed.hostname.toLowerCase())
    );
  } catch {
    return false;
  }
}

ipcMain.handle("pokuai:gemini-status", async () => ({
  configured: fs.existsSync(geminiApiKeyPath()),
  encryptionAvailable: await geminiEncryptionAvailable()
}));

ipcMain.handle("pokuai:gemini-save", async (_event, value) => {
  return saveGeminiApiKey(value);
});

ipcMain.handle("pokuai:gemini-clear", () => {
  return clearGeminiApiKey();
});

ipcMain.handle("pokuai:initial-state", () => {
  lastOutputDirectory = outputDirectory();

  return {
    platform: process.platform,
    outputDirectory: lastOutputDirectory,
    engine: engineStatus(),
    downloads: readDownloadHistory()
  };
});

ipcMain.handle("pokuai:list-downloads", () => {
  return readDownloadHistory();
});

ipcMain.handle("pokuai:select-video", async () => {
  const result = await dialog.showOpenDialog(
    mainWindow,
    {
      title: "Choose a source video",
      properties: ["openFile"],
      filters: [
        {
          name: "Video files",
          extensions: [
            "mp4",
            "mov",
            "mkv",
            "webm",
            "m4v",
            "avi"
          ]
        }
      ]
    }
  );

  return result.canceled ? null : result.filePaths[0];
});

ipcMain.handle("pokuai:choose-output", async () => {
  const result = await dialog.showOpenDialog(
    mainWindow,
    {
      title: "Choose output folder",
      properties: ["openDirectory", "createDirectory"]
    }
  );

  if (result.canceled) return null;

  lastOutputDirectory = result.filePaths[0];

  return lastOutputDirectory;
});

ipcMain.handle("pokuai:open-path", async (_event, requestedPath) => {
  if (
    typeof requestedPath !== "string" ||
    !requestedPath.trim() ||
    !lastOutputDirectory
  ) {
    throw new Error("Invalid output path.");
  }

  const target = path.resolve(requestedPath);
  const root = path.resolve(lastOutputDirectory);
  const relative = path.relative(root, target);

  const insideOutputFolder =
    !relative.startsWith("..") && !path.isAbsolute(relative);

  const knownHistoryFile = readDownloadHistory().some(
    item => path.resolve(item.path) === target
  );

  if (!insideOutputFolder && !knownHistoryFile) {
    throw new Error("Path is outside the selected output folder and download history.");
  }

  if (!fs.existsSync(target)) {
    throw new Error("The requested file or folder no longer exists.");
  }

  // WSL: open videos and folders through the Windows default application.
  if (process.platform === "linux") {
    let wslDetected = false;

    try {
      const version = fs.readFileSync("/proc/version", "utf8");
      wslDetected = /microsoft|wsl/i.test(version);
    } catch {
      wslDetected = false;
    }

    if (wslDetected) {
      const converted = spawnSync(
        "wslpath",
        ["-w", target],
        { encoding: "utf8", timeout: 5000 }
      );

      if (converted.error || converted.status !== 0) {
        throw new Error(
          "Could not convert the WSL path to a Windows path."
        );
      }

      const windowsPath = converted.stdout.trim();

      const opened = spawnSync(
        "cmd.exe",
        ["/c", "start", "", windowsPath],
        {
          encoding: "utf8",
          timeout: 10000,
          windowsHide: true
        }
      );

      if (opened.error || opened.status !== 0) {
        throw new Error(
          "Windows could not open this file. Check Windows file associations."
        );
      }

      return true;
    }
  }

  // Native Linux: use the desktop's configured default application.
  const result = await shell.openPath(target);

  if (result) {
    throw new Error(
      "Could not open the file: " + result +
      ". Install xdg-utils and configure a default video player."
    );
  }

  return true;
});

ipcMain.handle("pokuai:start-smartcut", async (_event, request) => {
  if (activeChild) {
    throw new Error("A SmartCut job is already running.");
  }

  const input = typeof request?.input === "string"
    ? request.input.trim()
    : "";

  if (!input) {
    throw new Error("Choose a video file or paste a YouTube link.");
  }

  const isURL = input.includes("://");

  if (isURL && !validYouTubeURL(input)) {
    throw new Error(
      "Use an HTTPS YouTube link or choose a local video file."
    );
  }

  if (
    !isURL &&
    (
      !fs.existsSync(input) ||
      !fs.statSync(input).isFile()
    )
  ) {
    throw new Error("The selected video file cannot be found.");
  }

  const options = request.options || {};

  const maxClips = Math.min(
    50,
    Math.max(1, Number(options.maxClips) || 5)
  );

  const clipDuration = Math.min(
    600,
    Math.max(15, Number(options.clipDuration) || 120)
  );

  const validRatios = ["9:16", "1:1", "4:5", "16:9"];

  const aspectRatio = validRatios.includes(options.aspectRatio)
    ? options.aspectRatio
    : "9:16";

  const validFraming = [
    "smart_fullscreen_crop",
    "original_blur_background",
    "clean_canvas",
    "split_screen",
    "podcast_cinematic"
  ];

  const framingStyle = validFraming.includes(options.framingStyle)
    ? options.framingStyle
    : null;

  const validCaptions = [
    "classic",
    "bold_highlight",
    "clean",
    "boxed"
  ];

  const captionTemplate = validCaptions.includes(options.captionTemplate)
    ? options.captionTemplate
    : "bold_highlight";

  const outDir = path.resolve(
    request.outputDirectory || outputDirectory()
  );

  const workDir = workspaceDirectory();

  fs.mkdirSync(outDir, { recursive: true });
  fs.mkdirSync(workDir, { recursive: true });

  lastOutputDirectory = outDir;

  const launch = engineLaunch();

  const args = [
    ...launch.prefix,
    input,
    "--workspace",
    workDir,
    "--output-dir",
    outDir,
    "--storage",
    "local",
    "--max-clips",
    String(maxClips),
    "--clip-duration",
    String(clipDuration),
    "--aspect-ratio",
    aspectRatio,
    "--caption-template",
    captionTemplate
  ];

  if (framingStyle) {
    args.push("--framing-style", framingStyle);
  }

  if (options.captions === false) {
    args.push("--no-captions");
  }

  if (options.watermark === false) {
    args.push("--no-watermark");
  }

  emit("started", {
    message: "Starting PokuAI SmartCut...",
    input,
    outputDirectory: outDir
  });

  const childEnvironment = {
    ...engineEnv(launch),
    POKUAI_OUTPUT_DIR: outDir,
    SMARTCUT_WORKSPACE: workDir
  };
  const storedGeminiApiKey = await readGeminiApiKey();
  if (storedGeminiApiKey) {
    childEnvironment.GEMINI_API_KEY = storedGeminiApiKey;
  } else if (app.isPackaged) {
    delete childEnvironment.GEMINI_API_KEY;
  }

  const child = spawn(
    launch.command,
    args,
    {
      // app.asar is a virtual archive, not a real working directory.
      // The app-owned work directory is writable and exists before spawn().
      cwd: app.isPackaged ? workDir : projectRoot,
      windowsHide: true,
      stdio: ["ignore", "pipe", "pipe"],
      env: childEnvironment
    }
  );

  activeChild = child;
  activeJobId = null;

  let stdoutBuffer = "";
  let stderrTail = "";

  function handleLine(line, stream) {
    const clean = line.trim();

    if (!clean) return;

    const jobMatch = clean.match(
      /^PokuAI SmartCut job:\s*([a-f0-9]+)/i
    );

    if (jobMatch) {
      activeJobId = jobMatch[1];
    }

    const progress = clean.match(
      /^\[\s*(\d{1,3})%\]\s*(.*)$/
    );

    if (progress) {
      emit("progress", {
        percent: Number(progress[1]),
        stage: progress[2] || "Processing"
      });

      return;
    }

    emit("log", {
      level: stream === "stderr" ? "warning" : "info",
      message: clean
    });

    if (stream === "stderr") {
      stderrTail = (
        stderrTail + clean + "\n"
      ).slice(-5000);
    }
  }

  function consume(stream, chunk) {
    stdoutBuffer += chunk.toString("utf8");

    const lines = stdoutBuffer.split(/\r?\n/);
    stdoutBuffer = lines.pop() || "";

    for (const line of lines) {
      handleLine(line, stream);
    }
  }

  child.stdout.on("data", chunk => consume("stdout", chunk));
  child.stderr.on("data", chunk => consume("stderr", chunk));

  child.on("error", error => {
    emit("failed", { message: error.message });
    activeChild = null;
    activeJobId = null;
  });

  child.on("close", code => {
    if (stdoutBuffer) {
      handleLine(stdoutBuffer, "stdout");
    }

    activeChild = null;

    if (code !== 0) {
      emit("failed", {
        message: stderrTail.trim() ||
          `SmartCut exited with code ${code}.`,
        exitCode: code
      });

      activeJobId = null;
      return;
    }

    let clips = [];
    let manifestPath = null;
    let jobOutput = outDir;

    if (activeJobId) {
      jobOutput = path.join(outDir, activeJobId);

      manifestPath = path.join(
        workDir,
        activeJobId,
        "manifest.json"
      );

      try {
        const manifest = JSON.parse(
          fs.readFileSync(manifestPath, "utf8")
        );

        clips = Array.isArray(manifest.clips)
          ? manifest.clips.map((clip, index) => ({
              title: clip.title || `Clip ${index + 1}`,
              caption: clip.caption || clip.description || "",
              path: clip.video_url || "",
              clipId: clip.clip_id || `clip-${index + 1}`
            }))
          : [];

      } catch (error) {
        emit("log", {
          level: "warning",
          message: `Could not read manifest: ${error.message}`
        });
      }
    }

    saveDownloadHistory(clips, activeJobId);

    emit("complete", {
      outputDirectory: jobOutput,
      manifestPath,
      clips,
      message: `Finished. ${clips.length} clip(s) created.`
    });

    activeJobId = null;
  });

  return { started: true };
});

ipcMain.handle("pokuai:cancel-smartcut", async () => {
  if (!activeChild) {
    return { cancelled: false };
  }

  activeChild.kill("SIGINT");

  return { cancelled: true };
});

app.whenReady().then(createWindow);

app.on("activate", () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    createWindow();
  }
});

app.on("before-quit", () => {
  if (activeChild) {
    activeChild.kill("SIGINT");
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});
