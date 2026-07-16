const { contextBridge, ipcRenderer } = require('electron');

console.log('✅ Preload loaded');

const bridge = {
  openPdf: () => ipcRenderer.invoke('open-pdf'),
  openJson: () => ipcRenderer.invoke('open-json'),
  saveJson: (payload) => ipcRenderer.invoke('save-json', payload),
  openExternalUrl: (href) => {
  if (
    typeof href !== "string" ||
    !href.toLowerCase().startsWith("https://outlook.office.com/")
  ) {
    return Promise.reject(new Error("Only Outlook Web links are allowed."));
  }

  return ipcRenderer.invoke("open-external-url", href);
},
};

contextBridge.exposeInMainWorld('api', bridge);
contextBridge.exposeInMainWorld('electron', bridge);