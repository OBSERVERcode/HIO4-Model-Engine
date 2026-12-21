const { contextBridge, ipcRenderer, webUtils } = require('electron');
contextBridge.exposeInMainWorld('desktopTheme', { setColors: (background,foreground) => ipcRenderer.send('title-theme',background,foreground) });
contextBridge.exposeInMainWorld('desktopLanguage', {
  load: () => ipcRenderer.invoke('load-ui-language'),
  save: language => ipcRenderer.invoke('save-ui-language', language),
});
contextBridge.exposeInMainWorld('physicalFiles',{choose:(kind,currentPath)=>ipcRenderer.invoke('choose-physical',kind,currentPath),pathFor:file=>webUtils.getPathForFile(file)});


contextBridge.exposeInMainWorld('projectFiles',{
  library:()=>ipcRenderer.invoke('project-file','','library'),
  backups:id=>ipcRenderer.invoke('project-file',id,'backups'),
  show:id=>ipcRenderer.invoke('project-file',id,'show'),
  copy:(id,changes)=>ipcRenderer.invoke('project-file',id,'copy',changes),
});

contextBridge.exposeInMainWorld('projectQuit',{
 listen:callback=>{
   const listener=()=>callback();
   ipcRenderer.on('project-quit-request',listener);
   ipcRenderer.send('project-quit-ready');
   return ()=>ipcRenderer.removeListener('project-quit-request',listener);
 },
 accept:()=>ipcRenderer.send('project-quit-accepted'),
});
