const { contextBridge, ipcRenderer, webUtils } = require('electron');
contextBridge.exposeInMainWorld('copyGalleryPng',bytes=>ipcRenderer.invoke('copy-gallery-png',bytes));
contextBridge.exposeInMainWorld('highModel',{
  path:(path,collection,lines)=>ipcRenderer.invoke('render-source',collection,path,lines),
  choose:(collection,lines)=>ipcRenderer.invoke('render-source',collection,null,lines),
  drop:(file,collection,lines)=>ipcRenderer.invoke('render-source',collection,webUtils.getPathForFile(file),lines),
  locate:collection=>ipcRenderer.invoke('render-source',collection,'retry')
});
contextBridge.exposeInMainWorld('desktopPreferences',{
 load:()=>ipcRenderer.invoke('ui-preferences-load'),
 set:(key,value)=>ipcRenderer.send('ui-preference',key,value)
});
contextBridge.exposeInMainWorld('desktopTheme', { setColors: (background,foreground) => ipcRenderer.send('title-theme',background,foreground) });
contextBridge.exposeInMainWorld('desktopFlagYears', {
  load: () => ipcRenderer.invoke('flag-years-load'),
  save: value => ipcRenderer.invoke('flag-years-save', value),
});
contextBridge.exposeInMainWorld('desktopLanguage', {
  load: () => ipcRenderer.invoke('load-ui-language'),
  save: language => ipcRenderer.invoke('save-ui-language', language),
});
contextBridge.exposeInMainWorld('physicalFiles',{choose:(kind,currentPath)=>ipcRenderer.invoke('choose-physical',kind,currentPath),pathFor:file=>webUtils.getPathForFile(file)});


contextBridge.exposeInMainWorld('projectFiles',{
  openDropped:file=>ipcRenderer.invoke('project-file','','open-dropped',webUtils.getPathForFile(file)),
  openDocument:()=>ipcRenderer.invoke('project-file','','open-document'),
  saveKnowledge:()=>ipcRenderer.invoke('project-file','','save-knowledge'),
  knowledge:()=>ipcRenderer.invoke('project-file','','knowledge'),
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
