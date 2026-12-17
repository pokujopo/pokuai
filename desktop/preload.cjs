const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("pokuai", {
  initialState: () => ipcRenderer.invoke("pokuai:initial-state"),
  listDownloads: () => ipcRenderer.invoke("pokuai:list-downloads"),
  selectVideo: () => ipcRenderer.invoke("pokuai:select-video"),
  chooseOutput: () => ipcRenderer.invoke("pokuai:choose-output"),
  startSmartCut: request =>
    ipcRenderer.invoke("pokuai:start-smartcut", request),
  cancelSmartCut: () =>
    ipcRenderer.invoke("pokuai:cancel-smartcut"),
  openPath: value =>
    ipcRenderer.invoke("pokuai:open-path", value),
  geminiStatus: () => ipcRenderer.invoke("pokuai:gemini-status"),
  saveGeminiApiKey: value => ipcRenderer.invoke("pokuai:gemini-save", value),
  clearGeminiApiKey: () => ipcRenderer.invoke("pokuai:gemini-clear"),

  onJobEvent: callback => {
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on("pokuai:job-event", listener);

    return () =>
      ipcRenderer.removeListener("pokuai:job-event", listener);
  }
});
