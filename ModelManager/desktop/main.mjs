import {registerFlagYears} from './flagYears.mjs';
import {registerFileActions} from './projectFiles.mjs';
import {registerHighModel} from './highModel.mjs';
import { app, BrowserWindow, clipboard, dialog, ipcMain, nativeImage, shell } from 'electron';
import { dirname, join, resolve } from 'node:path';
import { existsSync, statSync } from 'node:fs';
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import { startServer } from '../server/index.mjs';

const portable=existsSync(join(import.meta.dirname,'../runtime/python.exe'));
const development=!portable&&process.argv.includes('--development');
const userProfile=portable||(development&&!process.argv.includes('--workspace-data'));
const devId='HIO4.ModelManagerPro.Development';
if(development&&process.platform==='win32')app.setAppUserModelId(devId);
const smoke=process.argv.includes('--smoke-test');
let server;
let window;
let uiLanguage = 'en';
app.setName('HIO4 Model Manager Pro');
const testHome=development&&process.argv.includes('--release-tests')&&process.env.HIO4_MANAGER_DATA;
app.setPath('userData',testHome?resolve(testHome,'electron_profile'):smoke?join(app.getPath('temp'),'HIO4-smoke-'+process.pid):userProfile
  ?join(app.getPath('appData'),'HIO4 Model Manager Pro','profile')
  :resolve(import.meta.dirname,'../data/electron_profile'));
const languageFile = join(app.getPath('userData'), 'ui-language.txt');
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => {
    if (window) { if (window.isMinimized()) window.restore(); window.show(); window.focus(); }
  });
  app.whenReady().then(async () => {
    const savedLanguage = await readFile(languageFile, 'utf8').catch(() => '');
    uiLanguage = savedLanguage.trim() === 'en' ? 'en' : 'zh';
    if(development){
      const {refreshFrontend}=await import('./development.mjs');
      refreshFrontend();
    }
    server = await startServer(0);
    const origin = `http://127.0.0.1:${server.address().port}`;
    window = new BrowserWindow({
      icon: join(import.meta.dirname, '../public/model-manager-pro.ico'),
      title: 'HIO4 Model Manager Pro', width: 1440, height: 960,
      minWidth: 900, minHeight: 640, show: false, autoHideMenuBar: true,
      backgroundColor: '#ffffff',
      titleBarStyle: 'hidden',
      titleBarOverlay: { height: 36, color: '#ffffff', symbolColor: '#0d0d0d' },
      webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true, preload: join(import.meta.dirname, 'preload.cjs') },
    });
    if(development&&process.platform==='win32'){
      window.setAppDetails({appId:devId,appIconPath:join(import.meta.dirname,'../public/model-manager-pro.ico'),appIconIndex:0});
    }
    window.removeMenu();
    registerFileActions({ipcMain,dialog,shell,app,clipboard,nativeImage},window,()=>uiLanguage==='en');
    registerFlagYears(ipcMain,window,app.getPath('userData'));
    registerHighModel({ipcMain,dialog},window,()=>uiLanguage==='en');
    ipcMain.handle('load-ui-language', event => event.sender === window.webContents ? uiLanguage : null);
    ipcMain.handle('save-ui-language', async (event, language) => {
      if (event.sender !== window.webContents || !['zh', 'en'].includes(language)) {
        throw new Error('Invalid UI language request');
      }
      await mkdir(dirname(languageFile), {recursive: true});
      const temporary = languageFile + '.tmp';
      await writeFile(temporary, language + '\n', 'utf8');
      await rename(temporary, languageFile);
      uiLanguage = language;
    });
    ipcMain.handle('choose-physical', async(event,kind,currentPath)=>{
      if(event.sender!==window.webContents)return [];
      const current=typeof currentPath==='string'&&currentPath.trim()?resolve(currentPath):'';
      const start=current?(existsSync(current)&&statSync(current).isDirectory()?current:dirname(current)):undefined;
      const en = uiLanguage === 'en';
      const result=await dialog.showOpenDialog(window,{title:kind==='gallery'?(en?'Choose preview images':'选择介绍图'):kind==='cover'?(en?'Choose cover':'选择封面'):kind==='markdown'?(en?'Choose Workshop description':'选择创意工坊说明'):kind==='directory'?(en?'Choose an asset folder':'选择资源目录'):kind==='archive'?(en?'Choose a ZIP archive':'选择 ZIP 压缩包'):(en?'Import model files':'导入物理模型文件'),defaultPath:start,properties:kind==='directory'?['openDirectory']:['animations','declarations','resources','gallery','textures'].includes(kind)?['openFile','multiSelections']:['openFile'],filters:['texture','textures'].includes(kind)?[{name:'DDS / TGA',extensions:['dds','tga']}]:kind==='dds'?[{name:'DDS',extensions:['dds']}]:kind==='mesh'?[{name:'PDX Mesh',extensions:['mesh']}]:kind==='animation'?[{name:'PDX Animation',extensions:['anim']}]:['cover','gallery'].includes(kind)?[{name:'PNG / JPEG',extensions:['png','jpg','jpeg']}]:kind==='markdown'?[{name:'BBCode / Text',extensions:['bbcode','txt','md']}]:kind==='archive'?[{name:en?'ZIP archives':'ZIP 压缩包',extensions:['zip']}]:kind==='animations'?[{name:en?'Animation files':'动画文件',extensions:['anim']}]:kind==='declarations'?[{name:en?'Entity and pdxmesh declarations':'Entity 和 pdxmesh 声明',extensions:['asset','gfx']}]:[{name:en?'Models, textures, and declarations':'模型、贴图和声明',extensions:['txt','yml','tsv', 'mesh','asset','gfx','anim','dds','tga','png','jpg','jpeg','obj','glb','gltf','mtl','bin']}]});
      return result.canceled?[]:result.filePaths;
    });
    ipcMain.on('title-theme', (event, color, symbolColor) => {
      if (event.sender !== window.webContents) return;
      if (![color,symbolColor].every(value=>typeof value==='string' && /^#[0-9a-f]{6}$/i.test(value))) return;
      window.setTitleBarOverlay({color,symbolColor,height:36});
    });
    window.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
    window.webContents.on('will-navigate', (event, url) => {
      if (new URL(url).origin !== origin) event.preventDefault();
    });
    window.webContents.session.setPermissionRequestHandler((_contents, _permission, callback) => callback(false));
    let canExit=false,ready=false;
    ipcMain.on('project-quit-ready',event=>{
      if(event.sender===window.webContents)ready=true;
    });
    ipcMain.on('project-quit-accepted',event=>{
      if(event.sender!==window.webContents||event.senderFrame!==window.webContents.mainFrame)return;
      canExit=true;window.close();
    });
    window.webContents.on('did-start-loading',()=>{ready=false;});
    window.on('close',event=>{
      if(canExit||!ready||window.webContents.isDestroyed()||window.webContents.isCrashed())return;
      event.preventDefault();
      window.webContents.send('project-quit-request');
    });
    if(!smoke)window.once('ready-to-show', () => window.show());
    await window.loadURL(origin);
    if(smoke){
      for(let i=0;i<100;i++){
        const loaded=await window.webContents.executeJavaScript(
          "!!window.projectFiles && !!document.querySelector('[role=tab]') && !!document.querySelector('[data-project-settings]')");
        if(loaded){app.exit(0);return;}
        await new Promise(resolve=>setTimeout(resolve,200));
      }
      app.exit(2);
    }
  }).catch(error => {
    if(smoke){console.error(error);app.exit(3);return;}
    const hint=['EPERM','EACCES','EROFS'].includes(error.code)
      ?(uiLanguage==='en'?'Extract the application to a writable folder.\n':'请将管理器解压到有写入权限的文件夹。\n'):'';
    dialog.showErrorBox(uiLanguage === 'en' ? 'HIO4 Model Manager Pro could not start' : 'HIO4 Model Manager Pro 启动失败', hint+String(error));
    app.quit();
  });
  app.on('window-all-closed', () => app.quit());
  // Keep the project API available until every save prompt has finished.
  app.on('will-quit', () => server?.close());
}
