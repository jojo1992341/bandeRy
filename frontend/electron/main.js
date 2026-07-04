/**
 * electron/main.js
 *
 * Processus principal Electron. Responsabilités :
 * - créer la fenêtre desktop de l'application
 * - démarrer/arrêter le serveur backend Python local (FastAPI, uvicorn)
 * - charger le frontend (dev server Vite en développement, dist/ en prod)
 *
 * Aucune connexion réseau externe n'est établie : le backend écoute
 * exclusivement sur 127.0.0.1:8000.
 */

const { app, BrowserWindow } = require("electron");
const path = require("path");
const { spawn } = require("child_process");

const isDev = !app.isPackaged;

let mainWindow = null;
let backendProcess = null;

function startBackend() {
  // En production, le backend Python est empaqueté séparément
  // (voir backend/scripts/build_backend.sh) et lancé ici en tant que
  // sous-processus local. En développement, on suppose que l'utilisateur
  // lance `uvicorn app.main:app` manuellement dans backend/.
  if (isDev) {
    console.log("[electron] Mode développement : démarrez le backend manuellement avec uvicorn.");
    return;
  }

  const backendBinary = path.join(process.resourcesPath, "backend", "rythmo-backend");
  backendProcess = spawn(backendBinary, [], {
    stdio: "inherit",
  });

  backendProcess.on("error", (err) => {
    console.error("[electron] Impossible de démarrer le backend:", err);
  });
}

function stopBackend() {
  if (backendProcess) {
    backendProcess.kill();
    backendProcess = null;
  }
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1024,
    minHeight: 640,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      preload: path.join(__dirname, "preload.js"),
    },
    title: "Rythmo Studio",
  });

  if (isDev) {
    mainWindow.loadURL("http://127.0.0.1:5173");
    mainWindow.webContents.openDevTools();
  } else {
    mainWindow.loadFile(path.join(__dirname, "..", "dist", "index.html"));
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

app.whenReady().then(() => {
  startBackend();
  createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  stopBackend();
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("before-quit", () => {
  stopBackend();
});
