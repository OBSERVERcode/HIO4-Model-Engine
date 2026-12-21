import {resolve,dirname,extname,join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {mkdir,rename,unlink} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {fileProject,projectCopy,templateFolder} from '../server/index.mjs';

export function registerFileActions({ipcMain,dialog,shell,app},window,english){
 ipcMain.handle('project-file',async(event,id,action,changes)=>{
   if(event.sender!==window.webContents||event.senderFrame!==window.webContents.mainFrame)throw Error('Invalid project window');
   if(action==='library'){
     await mkdir(templateFolder,{recursive:true});
     const error=await shell.openPath(templateFolder);
     if(error)throw Error(error);
     return templateFolder;
   }
   const {path,name,managed,backups}=fileProject(id);
   if(action==='backups'){
     await mkdir(backups,{recursive:true});
     const error=await shell.openPath(backups);
     if(error)throw Error(error);
     return backups;
   }
   if(action==='show'){
     shell.showItemInFolder(path);
     return path;
   }
   if(action!=='copy')throw Error('Invalid project operation');
   const en=english();
   const title=en?'Save project as':'项目另存为';
   const suggested=(changes?.state?.project?.name||name).replace(/[<>:"/\\|?*\x00-\x1f]/g,'_').trim().slice(0,95)||'Project';
   const result=await dialog.showSaveDialog(window,{
     title,defaultPath:join(app.getPath('documents'),suggested+'.sqlite'),
     filters:[{name:'SQLite',extensions:['sqlite','db']}]
   });
   if(result.canceled||!result.filePath)return null;
   const dest=resolve(result.filePath);
   if(!['.sqlite','.db'].includes(extname(dest).toLowerCase()))throw Error(en?'Choose a SQLite file.':'请选择 .sqlite 或 .db 文件');
   if(managed(dest)||['-wal','-shm','-journal'].some(s=>existsSync(dest+s)))
     throw Error(en?'Choose another file. This database is managed or in use.':'请另选文件，不能覆盖管理器项目或使用中的数据库');
   // Only the OS file dialog provides the destination. Finish and check the
   // database before replacing an existing, user-confirmed destination.
   const temp=join(dirname(dest),'.'+randomUUID()+'.sqlite');
   try{
     await projectCopy(id,temp,changes);
     await rename(temp,dest);
   }finally{await unlink(temp).catch(()=>{});}
   return dest;
 });
}
