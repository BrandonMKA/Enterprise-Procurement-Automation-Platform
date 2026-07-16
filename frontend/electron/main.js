const { app, BrowserWindow, ipcMain, dialog, shell } = require("electron");
const path = require("node:path");
const fs = require("node:fs");
const { spawn } = require("node:child_process");
const http = require("node:http");
const { autoUpdater } = require("electron-updater");

const API_HOST = "127.0.0.1";
const API_PORT = 8000;
const API_BASE = `http://${API_HOST}:${API_PORT}`;
const VITE_DEV_URL = "http://127.0.0.1:5173";
const isDev = !app.isPackaged;

let mainWindow = null;
let backendProcess = null;
let backendStartedByElectron = false;

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function httpGet(url) {
  return new Promise((resolve, reject) => {
    const req = http.get(url, (res) => {
      let data = "";

      res.on("data", (chunk) => {
        data += chunk;
      });

      res.on("end", () => {
        resolve({
          ok: !!res.statusCode && res.statusCode >= 200 && res.statusCode < 300,
          status: res.statusCode,
          body: data,
        });
      });
    });

    req.on("error", reject);

    req.setTimeout(2000, () => {
      req.destroy(new Error("Request timed out"));
    });
  });
}

async function isBackendHealthy() {
  try {
    const res = await httpGet(`${API_BASE}/health`);
    return !!res.ok;
  } catch {
    return false;
  }
}

function pathExists(p) {
  try {
    return fs.existsSync(p);
  } catch {
    return false;
  }
}

function getProjectRoot() {
  return path.resolve(__dirname, "..", "..");
}

function getBackendDir() {
  return path.join(getProjectRoot(), "backend");
}

function getPythonCommand() {
  if (process.env.PYTHON_PATH) {
    return process.env.PYTHON_PATH;
  }

  const projectRoot = getProjectRoot();

  if (process.platform === "win32") {
    const backendVenvPython = path.join(
      projectRoot,
      "backend",
      ".venv",
      "Scripts",
      "python.exe"
    );

    if (pathExists(backendVenvPython)) return backendVenvPython;

    const rootVenvPython = path.join(
      projectRoot,
      ".venv",
      "Scripts",
      "python.exe"
    );

    if (pathExists(rootVenvPython)) return rootVenvPython;

    return "python";
  }

  const backendVenvPython = path.join(
    projectRoot,
    "backend",
    ".venv",
    "bin",
    "python"
  );

  if (pathExists(backendVenvPython)) return backendVenvPython;

  const rootVenvPython = path.join(projectRoot, ".venv", "bin", "python");

  if (pathExists(rootVenvPython)) return rootVenvPython;

  return "python3";
}

function getBackendExecutablePath() {
  if (!app.isPackaged) return null;

  if (process.platform === "win32") {
    return path.join(process.resourcesPath, "te-backend", "te-backend.exe");
  }

  return path.join(process.resourcesPath, "te-backend", "te-backend");
}

function startBackend() {
  if (app.isPackaged) {
    const backendExe = getBackendExecutablePath();

    console.log(`Starting packaged backend: ${backendExe}`);

    backendProcess = spawn(backendExe, [], {
      cwd: path.dirname(backendExe),
      stdio: "pipe",
      shell: false,
    });
  } else {
    const backendDir = getBackendDir();
    const pythonCmd = getPythonCommand();

    console.log(`Starting dev backend with Python: ${pythonCmd}`);
    console.log(`Backend cwd: ${backendDir}`);

    backendProcess = spawn(
      pythonCmd,
      [
        "-m",
        "uvicorn",
        "api.main:app",
        "--host",
        API_HOST,
        "--port",
        String(API_PORT),
      ],
      {
        cwd: backendDir,
        stdio: "pipe",
        shell: process.platform === "win32",
      }
    );
  }

  backendStartedByElectron = true;

  backendProcess.stdout?.on("data", (data) => {
    console.log(`[backend] ${data.toString().trimEnd()}`);
  });

  backendProcess.stderr?.on("data", (data) => {
    console.error(`[backend error] ${data.toString().trimEnd()}`);
  });

  backendProcess.on("exit", (code, signal) => {
    console.log(`[backend] exited with code=${code} signal=${signal}`);
    backendProcess = null;
  });

  backendProcess.on("error", (err) => {
    console.error("[backend] failed to start:", err);
  });
}

async function ensureBackendRunning() {
  if (await isBackendHealthy()) {
    console.log("Backend already running.");
    return;
  }

  console.log("Backend not running. Starting backend...");
  startBackend();

  const maxAttempts = 300;

  for (let i = 0; i < maxAttempts; i += 1) {
    if (await isBackendHealthy()) {
      console.log("Backend is healthy.");
      return;
    }

    await wait(500);
  }

  throw new Error(
    "Backend did not become healthy in time. The packaged backend may have crashed."
  );
}

async function waitForVite(url, attempts = 40, delayMs = 500) {
  for (let i = 0; i < attempts; i += 1) {
    try {
      const res = await httpGet(url);

      if (res.ok || (res.status && res.status < 500)) {
        return true;
      }
    } catch (_) {}

    await wait(delayMs);
  }

  return false;
}

async function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1400,
    height: 900,
    icon: path.join(__dirname, "../build/icon.png"),
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  if (isDev) {
    const viteReady = await waitForVite(VITE_DEV_URL);

    if (!viteReady) {
      throw new Error(`Vite dev server was not reachable at ${VITE_DEV_URL}`);
    }

    await mainWindow.loadURL(VITE_DEV_URL);
    mainWindow.webContents.openDevTools({ mode: "detach" });
  } else {
    const indexPath = path.join(__dirname, "../dist/index.html");
    await mainWindow.loadFile(indexPath);
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

function setupAutoUpdater() {
  if (isDev) return;

  autoUpdater.autoDownload = true;

  autoUpdater.on("error", (err) => {
    console.error("[updater] error:", err);
  });

  autoUpdater.on("update-downloaded", () => {
    dialog
      .showMessageBox({
        type: "info",
        title: "Update Ready",
        message: "A new version has been downloaded. Restart now to install it?",
        buttons: ["Restart now", "Later"],
        defaultId: 0,
        cancelId: 1,
      })
      .then((result) => {
        if (result.response === 0) {
          autoUpdater.quitAndInstall();
        }
      });
  });

  autoUpdater.checkForUpdatesAndNotify();
}

async function bootstrap() {
  await ensureBackendRunning();
  await createWindow();
  setupAutoUpdater();
}

app.whenReady().then(bootstrap).catch((err) => {
  console.error("App bootstrap failed:", err);

  dialog.showErrorBox(
    "Startup Error",
    ["The desktop app could not start correctly.", "", `Details: ${err.message}`].join("\n")
  );

  app.quit();
});

app.on("before-quit", () => {
  if (backendStartedByElectron && backendProcess && !backendProcess.killed) {
    try {
      backendProcess.kill();
    } catch (err) {
      console.error("Failed to stop backend process:", err);
    }
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("activate", async () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    try {
      await ensureBackendRunning();
      await createWindow();
    } catch (err) {
      console.error("Failed to reactivate app:", err);
    }
  }
});

ipcMain.handle("open-pdf", async () => {
  const { canceled, filePaths } = await dialog.showOpenDialog({
    filters: [{ name: "PDF", extensions: ["pdf"] }],
    properties: ["openFile"],
  });

  if (canceled) return null;

  const file = fs.readFileSync(filePaths[0]);

  return {
    path: filePaths[0],
    buffer: file.buffer.slice(file.byteOffset, file.byteOffset + file.byteLength),
  };
});

ipcMain.handle("open-json", async () => {
  const { canceled, filePaths } = await dialog.showOpenDialog({
    filters: [{ name: "JSON", extensions: ["json"] }],
    properties: ["openFile"],
  });

  if (canceled) return null;

  const json = JSON.parse(fs.readFileSync(filePaths[0], "utf-8"));

  return {
    path: filePaths[0],
    json,
  };
});

ipcMain.handle("save-json", async (_event, { initialPath, jsonData }) => {
  const res = await dialog.showSaveDialog({
    defaultPath: initialPath,
    filters: [{ name: "JSON", extensions: ["json"] }],
  });

  if (res.canceled) return null;

  fs.writeFileSync(res.filePath, JSON.stringify(jsonData, null, 2), "utf-8");

  return {
    path: res.filePath,
  };
});

ipcMain.handle("open-external-url", async (_event, href) => {
  if (
    typeof href !== "string" ||
    !href.toLowerCase().startsWith("https://outlook.office.com/")
  ) {
    throw new Error("Only Outlook Web links are allowed.");
  }

  await shell.openExternal(href);
});