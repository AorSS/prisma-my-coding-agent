const { contextBridge } = require('electron');

contextBridge.exposeInMainWorld('prismaDesktop', {
  platform: process.platform,
  versions: {
    electron: process.versions.electron,
    chrome: process.versions.chrome,
    node: process.versions.node,
  },
  serverUrl: process.env.PRISMA_SERVER_URL || 'http://127.0.0.1:8765',
});
