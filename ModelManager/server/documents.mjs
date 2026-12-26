// Document identity is the physical path selected on the desktop or resolved
// from a library token. Never accept an original file path from HTTP clients.
import {existsSync,lstatSync,readFileSync,writeFileSync,renameSync,realpathSync,unlinkSync,mkdirSync,copyFileSync,constants} from 'node:fs';
import {join,dirname,resolve,extname,sep as processSeparator} from 'node:path';
import {randomUUID} from 'node:crypto';

const key=p=>process.platform==='win32'?resolve(p).toLowerCase():resolve(p);
const sidecar=db=>db+'.document.json';
const conflict='项目文件已在外部更改。请重新加载或另存为新文件。';
const valid=p=>['.sqlite','.db','.sqlite3','.sql'].includes(extname(p).toLowerCase());
function stamp(path){
  if(!existsSync(path))return '';
  const part=p=>{
    const stat=lstatSync(p,{bigint:true});
    if(!stat.isFile()||stat.isSymbolicLink())throw Error('项目文件路径无效');
    return [stat.dev,stat.ino,stat.size,stat.mtimeNs,stat.ctimeNs].join('/');
  };
  return part(path)+(existsSync(path+'-wal')?':'+part(path+'-wal'):'');
}
function idle(path){
  if(['-wal','-shm','-journal'].some(s=>existsSync(path+s)))throw Error('项目数据库正在使用中，请稍后重试');
}
function removeTemp(path){
  for(const suffix of ['','-journal','-wal','-shm'])if(existsSync(path+suffix))unlinkSync(path+suffix);
}
function temporary(path){return join(dirname(path),'.'+randomUUID()+'.sqlite');}

export function documentFor(db){
  if(!existsSync(sidecar(db)))return null;
  const record=JSON.parse(readFileSync(sidecar(db),'utf8'));
  if(!record.path||!valid(record.path)||!record.stamp||!record.work||key(record.path)===key(db))
    throw Error('项目文件关联无效');
  return record;
}
export function linkDocument(db,path){
  const file=sidecar(db),temp=file+'.'+randomUUID()+'.tmp';
  const record={path:realpathSync(path),stamp:stamp(path),work:stamp(db)};
  if(!record.stamp||!record.work||key(db)===key(record.path))throw Error('项目文件关联无效');
  writeFileSync(temp,JSON.stringify(record),{flag:'wx'});
  renameSync(temp,file);
}
export function documentStatus(db){
  const doc=documentFor(db);
  if(!doc)return {};
  const current=stamp(doc.path);
  return {path:doc.path,missing:!current,changed:doc.stamp!==current,local:doc.work!==stamp(db)};
}

export function documents({tabs,projectFolder,saveFolder,callBridge,forget}){
  const locks=new Set();
  async function exclusive(db,path,task){
    const keys=[key(db),key(path)];
    if(keys.some(k=>locks.has(k)))throw Error('请等待当前操作完成');
    keys.forEach(k=>locks.add(k));
    try{return await task();}finally{keys.forEach(k=>locks.delete(k));}
  }
  function checkPath(path){
    if(!valid(path)||key(path)!==key(realpathSync(path)))throw Error('请选择普通 SQLite 项目文件');
    const home=key(dirname(projectFolder));
    if(key(path).startsWith(home+processSeparator)&&!key(path).startsWith(key(saveFolder)+processSeparator))
      throw Error('工作库请从项目列表打开');
  }
  function existing(path){
    return tabs.list().items.find(item=>item.document&&key(item.document)===key(path));
  }
  async function stage(path,temp){
    checkPath(path);
    const version=stamp(path);
    const answer=await callBridge({action:'document_stage',source:path,db:temp});
    if(!answer.ok)throw Error(answer.error);
    if(!version||stamp(path)!==version)throw Error(conflict);
    return answer.result;
  }
  async function open(path){
    checkPath(path);
    const item=existing(path);
    if(item)return tabs.select(item.id);
    const db=join(projectFolder,randomUUID(),'project.sqlite');
    return exclusive(db,path,async()=>{
      mkdirSync(dirname(db),{recursive:true});
      try{
        const info=await stage(path,db);
        if(info.detached)return tabs.register(db,info.name,true);
        linkDocument(db,path);
        return tabs.register(db,info.name);
      }catch(error){removeTemp(db);throw error;}
    });
  }
  async function refresh(id,discard=false,manual=false){
    const db=tabs.get(id),doc=documentFor(db);
    if(!doc&&!manual)return tabs.list();
    return exclusive(db,doc?.path||db,async()=>{
      const state=documentStatus(db);
      if(manual&&!state.changed){
        // A tool may have updated only the working copy. Keep its unsaved flag.
        const checked=await callBridge({action:'check_saved',db});
        if(!checked.ok)throw Error(checked.error);
        forget(db);
        tabs.name(db,checked.result.name);
        return {tabs:tabs.list(),local:!!documentStatus(db).local};
      }
      if(!discard&&state.local)throw Error(conflict);
      if(!discard&&!state.changed)return tabs.list();
      if(state.missing)throw Error('项目文件已移动或删除，请另存为新文件');
      const before=stamp(db),temp=temporary(db);
      try{
        const info=await stage(doc.path,temp);
        if(info.detached)throw Error('文本备份请作为新项目导入');
        if(stamp(db)!==before)throw Error(conflict);
        idle(db);
        renameSync(temp,db);
        forget(db);
        linkDocument(db,doc.path);
        tabs.name(db,info.name);
        return manual?{tabs:tabs.list(),local:false}:tabs.list();
      }finally{removeTemp(temp);}
    });
  }
  async function save(id,dest,changes={}){
    const db=tabs.get(id),doc=documentFor(db);
    if(!dest&&!doc)return tabs.saved(id);
    const path=dest||doc.path;
    const same=doc&&key(doc.path)===key(path);
    const other=existing(path);
    if(other&&other.id!==id)throw Error('目标文件已关联其他项目，请另选文件');
    return exclusive(db,path,async()=>{
      if(existsSync(path))checkPath(path);
      const version=stamp(path),before=stamp(db);
      if(same&&doc.stamp!==version)throw Error(conflict);
      if(same&&before===doc.work&&!changes.state&&!changes.batch)return tabs.saved(id);
      idle(path);
      const temp=temporary(path),next=temporary(db);
      try{
        const result=await callBridge({action:'desktop_copy',db,target:temp,changes});
        if(!result.ok)throw Error(result.error);
        const updated=!!(changes.state||changes.batch);
        if(updated){idle(db);copyFileSync(temp,next,constants.COPYFILE_EXCL);}
        if(version!==stamp(path)||before!==stamp(db))throw Error(conflict);
        idle(path);
        if(version){
          const folder=join(dirname(projectFolder),'backups',id);
          mkdirSync(folder,{recursive:true});
          // Keep one last on-disk document alongside the working library's
          // rolling revision backups. Do not accumulate a full DB per Ctrl+S.
          const previous=join(folder,'document-previous.sqlite');
          const backup=temporary(previous);
          try{
            copyFileSync(path,backup,constants.COPYFILE_EXCL);
            renameSync(backup,previous);
          }finally{removeTemp(backup);}
        }
        if(version!==stamp(path)||before!==stamp(db))throw Error(conflict);
        idle(path);
        renameSync(temp,path);
        if(updated){renameSync(next,db);forget(db);}
        linkDocument(db,path);
        if(changes.state?.project?.name)tabs.name(db,changes.state.project.name);
        return tabs.saved(id);
      }finally{removeTemp(temp);removeTemp(next);}
    });
  }
  return {open,refresh,save,locked:db=>locks.has(key(db))};
}
