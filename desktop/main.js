/**
 * Prisma Cross-Platform Desktop Shell (Electron — Windows / macOS / Linux)
 * - Auto-spawns the local Python Prisma Core backend (configurable via PRISMA_AUTO_SPAWN=0)
 * - Provides System Tray icon & quick menu
 * - Enforces contextIsolation: true and sandbox: true
 */
const { app, BrowserWindow, Menu, Tray, shell, nativeImage } = require('electron');
const { spawn } = require('child_process');
const path = require('path');

const PRISMA_PORT = process.env.PRISMA_PORT || '8765';
const PRISMA_URL = process.env.PRISMA_SERVER_URL || `http://127.0.0.1:${PRISMA_PORT}`;
const AUTO_SPAWN = process.env.PRISMA_AUTO_SPAWN !== '0';

let mainWindow = null;
let tray = null;
let backendProc = null;

function startLocalBackend() {
  if (!AUTO_SPAWN || process.env.PRISMA_SERVER_URL) return;
  const projectRoot = path.resolve(__dirname, '..');
  const pythonBin = process.env.PRISMA_PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
  backendProc = spawn(pythonBin, ['run.py', '--web', '--port', String(PRISMA_PORT)], {
    cwd: projectRoot,
    stdio: 'ignore',
    windowsHide: true,
  });
  backendProc.on('error', () => {
    backendProc = null;
  });
}

function stopLocalBackend() {
  if (backendProc && !backendProc.killed) {
    try {
      backendProc.kill('SIGTERM');
    } catch {}
    backendProc = null;
  }
}

function createMainWindow() {
  mainWindow = new BrowserWindow({
    width: 1360,
    height: 860,
    minWidth: 960,
    minHeight: 640,
    title: 'Prisma Desktop',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  const loadWithRetry = (attempt = 0) => {
    mainWindow.loadURL(PRISMA_URL).catch(() => {
      if (attempt < 10) setTimeout(() => loadWithRetry(attempt + 1), 600);
    });
  };
  loadWithRetry();

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: 'deny' };
  });
}

function createSystemTray() {
  try {
    const iconPath = path.resolve(__dirname, '..', 'src', 'web', 'static', 'icon-192.png');
    const icon = nativeImage.createFromPath(iconPath);
    tray = new Tray(icon.isEmpty() ? nativeImage.createEmpty() : icon.resize({ width: 18, height: 18 }));
    tray.setToolTip('Prisma Desktop');
    tray.setContextMenu(
      Menu.buildFromTemplate([
        { label: 'Show Prisma', click: () => mainWindow && mainWindow.show() },
        { label: 'Reload UI', click: () => mainWindow && mainWindow.reload() },
        { type: 'separator' },
        { label: 'Quit Prisma', click: () => app.quit() },
      ])
    );
  } catch {}
}

app.whenReady().then(() => {
  startLocalBackend();
  createMainWindow();
  createSystemTray();
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createMainWindow();
  });
});

app.on('before-quit', stopLocalBackend);

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    stopLocalBackend();
    app.quit();
  }
});
