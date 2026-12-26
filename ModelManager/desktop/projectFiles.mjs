import {isAbsolute,resolve,dirname,basename,extname,join} from 'node:path';
import {randomUUID} from 'node:crypto';
import {mkdir,rename,unlink,realpath,open} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {fileProject,projectCopy,openDocument,saveDocument,templateFolder,saveFolder,knowledgeFolder,knowledgeCopy} from '../server/index.mjs';

export function registerFileActions({ipcMain,dialog,shell,app,clipboard,nativeImage},window,english){
 if(clipboard&&nativeImage)ipcMain.handle('copy-gallery-png',(event,bytes)=>{
   if(event.sender!==window.webContents||event.senderFrame!==window.webContents.mainFrame)throw Error('Invalid project window');
   if(!(bytes instanceof Uint8Array)||bytes.length<33||bytes.length>128*1024*1024)throw Error('Invalid image size');
   const png=Buffer.from(bytes.buffer,bytes.byteOffset,bytes.byteLength);
   if(png.subarray(0,16).toString('hex')!=='89504e470d0a1a0a0000000d49484452')throw Error('Invalid PNG');
   const w=png.readUInt32BE(16),h=png.readUInt32BE(20);
   if(!w||!h||w>4096||w*h>96*1024*1024)throw Error('Image too large for clipboard');
   const image=nativeImage.createFromBuffer(png);
   if(image.isEmpty())throw Error('Cannot decode image');
   clipboard.writeImage(image);
 });
 ipcMain.handle('project-file',async(event,id,action,changes)=>{
   if(event.sender!==window.webContents||event.senderFrame!==window.webContents.mainFrame)throw Error('Invalid project window');
   if(action==='library'||action==='knowledge'){
     const folder=action==='library'?templateFolder:knowledgeFolder;
     await mkdir(folder,{recursive:true});
     const error=await shell.openPath(folder);
     if(error)throw Error(error);
     return folder;
   }
   if(action==='save-knowledge'){
     const en=english();
     await mkdir(knowledgeFolder,{recursive:true});
     const result=await dialog.showSaveDialog(window,{
       title:en?'Save knowledge (JSON + Excel)':'知识库另存为（JSON + Excel）',
       defaultPath:join(knowledgeFolder,'knowledge-copy.json'),
       filters:[{name:'JSON',extensions:['json']}]
     });
     if(result.canceled||!result.filePath)return null;
     const target=resolve(result.filePath);
     const sheet=target.slice(0,-5)+'.xlsx';
     if(extname(target).toLowerCase()!=='.json'||existsSync(target)||existsSync(sheet))
       throw Error(en?'Choose a name unused by both JSON and Excel files.':'请选择 JSON 和 Excel 均未占用的新文件名');
     const {json,xlsx}=await knowledgeCopy();
     // Reserve both names exclusively. Only remove files created in this call.
     const created=[];
     try{
       for(const path of [target,sheet])created.push({path,handle:await open(path,'wx')});
       await created[0].handle.writeFile(json);
       await created[1].handle.writeFile(xlsx);
       for(const file of created)await file.handle.close();
     }catch(error){
       for(const {path,handle} of created){
         await handle.close().catch(()=>{});
         await unlink(path).catch(()=>{});
       }
       throw error;
     }
     return target;
   }
   if(action==='open-dropped'){
     if(typeof changes!=='string'||!isAbsolute(changes))throw Error('请选择普通 SQLite 项目文件');
     return openDocument(resolve(changes));
   }
   if(action==='open-document'){
     const picked=await dialog.showOpenDialog(window,{title:english()?'Open project':'打开项目文件',
       defaultPath:saveFolder,properties:['openFile'],filters:[{name:'SQLite',extensions:['sqlite','sqlite3','db','sql']}]});
     if(picked.canceled||!picked.filePaths.length)return null;
     return openDocument(resolve(picked.filePaths[0]));
   }
   const {path,name,managed,backups,document,kind}=fileProject(id);
   if(action==='backups'){
     await mkdir(backups,{recursive:true});
     const error=await shell.openPath(backups);
     if(error)throw Error(error);
     return backups;
   }
   if(action==='show'){
     shell.showItemInFolder(document||path);
     return document||path;
   }
   if(action!=='copy')throw Error('Invalid project operation');
   const en=english();
   const title=en?'Save project as':'项目另存为';
   // Keep translated titles in the database. Generated filenames are portable ASCII.
   const titleText=changes?.state?.project?.name||name;
   const stem=titleText.normalize('NFKD').replace(/[\u0300-\u036f]/g,'')
     .replace(/[^A-Za-z0-9_-]+/g,'-').slice(0,85).replace(/^[-_]+|[-_]+$/g,'');
   const useId=!stem||/[^\x00-\x7f]/.test(titleText)||/^(con|prn|aux|nul|com[0-9]|lpt[0-9])$/i.test(stem);
   const suggested=(stem||'Project')+(useId?'-'+id.slice(0,8):'');
   await mkdir(saveFolder,{recursive:true});
   const result=await dialog.showSaveDialog(window,{
     title,defaultPath:join(saveFolder,suggested+'.sqlite'),
     filters:[{name:'SQLite',extensions:['sqlite','db']}]
   });
   if(result.canceled||!result.filePath)return null;
   const dest=resolve(result.filePath);
   if(!['.sqlite','.db'].includes(extname(dest).toLowerCase()))throw Error(en?'Choose a SQLite file.':'请选择 .sqlite 或 .db 文件');
   const parent=await realpath(dirname(dest));
   const physical=join(parent,basename(dest));
   // Allow ordinary files only in the public project folder, never a working DB or a junction into it.
   const inside=managed(dest)||managed(physical);
   const expected=join(await realpath(dirname(saveFolder)),basename(saveFolder));
   const folder=dirname(dest);
   const publicFile=(folder===saveFolder&&parent===expected)||
     (dirname(folder)===saveFolder&&dirname(parent)===expected&&basename(folder)===basename(parent)
       &&!basename(folder).startsWith('.')&&!['backups','备份','exports','published'].includes(basename(folder).toLowerCase()));
   if((inside&&!publicFile)||['-wal','-shm','-journal'].some(s=>existsSync(dest+s)))
     throw Error(en?'Choose another file. This database is managed or in use.':'请另选文件，不能覆盖管理器项目或使用中的数据库');
   // Only the OS file dialog provides the destination. Finish and check the
   // database before replacing an existing, user-confirmed destination.
   if(kind!=='batch'){
     await saveDocument(id,dest,changes);
     return dest;
   }
   const temp=join(dirname(dest),'.'+randomUUID()+'.sqlite');
   try{
     await projectCopy(id,temp,changes);
     await rename(temp,dest);
   }finally{await unlink(temp).catch(()=>{});}
   return dest;
 });
}
