import {documentFor} from './documents.mjs';
import {lstatSync, readdirSync, rmdirSync, rmSync, existsSync, readFileSync, writeFileSync, renameSync} from 'node:fs';
import {join, relative, resolve, dirname, basename} from 'node:path';
import {randomUUID} from 'node:crypto';

// Storage keys identify working copies, including copies with the same project_uid.
export function projects(data, current) {
  const file = join(data,'project-tabs.json');
  const names = new Map();
  const fresh=new Set(), batches=new Map();
  const valid = id => typeof id==='string' && (id==='main'||/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/.test(id));
  function path(id) {
    if (!valid(id)) throw Error('项目标识无效');
    return id==='main'?join(data,'project.sqlite'):join(data,'projects',id,'project.sqlite');
  }
  function key(db) {
    const id=db===path('main')?'main':basename(dirname(db));
    if(path(id)!==resolve(db))throw Error('项目目录无效');
    return id;
  }
  let open=[], active='', closedAll=false;
  const available=id=>valid(id)&&existsSync(path(id));
  if(existsSync(file))try{
    const saved=JSON.parse(readFileSync(file,'utf8'));
    for(const {id,name,kind,origin} of saved.items)if(available(id)){
      names.set(id,name);
      if(kind==='batch')batches.set(id,origin||'');
    }
    for(const id of saved.fresh||[])if(id!=='main'&&names.has(id))fresh.add(id);
    open=saved.open.filter(id=>names.has(id));
    closedAll=saved.open.length===0;
    active=open.includes(saved.active)?saved.active:open[0]||'';
  }catch(err){
    if(!(err instanceof SyntaxError||err instanceof TypeError))throw err;
    renameSync(file,file+'.'+randomUUID()+'.damaged');
    names.clear();batches.clear();fresh.clear();open=[];
  }
  if(!existsSync(file)&&existsSync(join(data,'projects'))){
    for(const id of readdirSync(join(data,'projects')))if(id!=='main'&&available(id))
      names.set(id,'恢复的项目 '+id.slice(0,8));
  }
  if(existsSync(path('main'))&&!names.has('main'))names.set('main','主项目');
  if(!closedAll&&!active&&existsSync(current)){
    const db=resolve(data,readFileSync(current,'utf8').trim());
    if(existsSync(db)&&db.endsWith('project.sqlite')&&valid(basename(dirname(db)))&&db===path(basename(dirname(db))))active=key(db);
    else if(db===path('main')&&existsSync(db))active='main';
  }
  if(!closedAll&&!active&&names.size)active=names.keys().next().value;
  if(active){
    if(!names.has(active))names.set(active,'项目');
    if(!open.includes(active))open.push(active);
  }
  function atomic(target,content){
    const temp=target+'.'+randomUUID()+'.tmp';
    writeFileSync(temp,content,'utf8');
    renameSync(temp,target);
  }
  const list=()=>({fresh:[...fresh],items:[...names].map(([id,name])=>{
    if(batches.has(id))return {id,name,kind:'batch',origin:batches.get(id)};
    const document=documentFor(path(id))?.path;
    return document?{id,name,document}:{id,name};
  }),open,active});
  function save(){
    if(active)atomic(current,relative(data,path(active)));
    else rmSync(current,{force:true});
    atomic(file,JSON.stringify(list()));
    return list();
  }
  // Reconcile stale working copies left by an earlier session.
  if(existsSync(file)&&readFileSync(file,'utf8')!==JSON.stringify(list()))save();
  function select(id){
    if(!names.has(id)||!available(id))throw Error('项目不存在，请重新打开');
    if(!open.includes(id))open.push(id);
    active=id;
    return save();
  }
  function close(id){
    const idx=open.indexOf(id);
    if(idx<0)throw Error('项目标签已关闭');
    open.splice(idx,1);
    if(id===active)active=open[Math.min(idx,open.length-1)]||'';
    return save();
  }
  function discard(id){
    if(!valid(id)||id==='main'||!fresh.has(id)||!open.includes(id))
      throw Error('只能清理已打开且未保存的新项目');
    const db=get(id), dir=dirname(db);
    function plain(p,folder){
      const stat=lstatSync(p);
      if(stat.isSymbolicLink()||!(folder?stat.isDirectory():stat.isFile()))
        throw Error('项目缓存路径异常，已停止清理');
    }
    plain(dirname(dir),true);
    plain(dir,true);
    plain(db,false);
    const staged=join(dir,'selected_files');
    const owned=[db];
    for(const suffix of ['-wal','-shm','-journal']){
      if(existsSync(db+suffix)){plain(db+suffix,false);owned.push(db+suffix);}
    }
    if(existsSync(staged)){
      plain(staged,true);
      for(const uuid of readdirSync(staged)){
        if(!valid(uuid)||uuid==='main')continue;
        const copy=join(staged,uuid);
        plain(copy,true);
        owned.push(copy);
      }
    }
    // Only retire the database and manager-owned import copies. Exports stay in place.
    const before=list(), moved=[];
    const token='.discard-'+randomUUID();
    try{
      for(const p of owned){renameSync(p,p+token);moved.push(p);}
      const idx=open.indexOf(id);
      open=open.filter(x=>x!==id);
      names.delete(id);fresh.delete(id);
      if(active===id)active=open[Math.min(idx,open.length-1)]||'';
      save();
    }catch(error){
      open=before.open;active=before.active;
      names.clear();for(const item of before.items)names.set(item.id,item.name);
      fresh.add(id);
      for(const p of moved.reverse())renameSync(p+token,p);
      if(active)atomic(current,relative(data,path(active)));
      throw error;
    }
    for(const p of moved)rmSync(p+token,{recursive:true,maxRetries:3});
    for(const p of [staged,dir])if(existsSync(p)&&!readdirSync(p).length)rmdirSync(p);
    return list();
  }
  function register(db,name,isNew=false,kind='',origin=''){
    if(kind==='batch')batches.set(key(db),origin);
    const id=key(db); if(isNew&&id!=='main')fresh.add(id); names.set(id,name);return select(id);
  }
  function name(db,value){
    const id=key(db);
    if(value&&names.has(id)&&names.get(id)!==value){names.set(id,value);save();}
  }
  function get(id){
    if(id==null)return path(active||'main');
    if(!open.includes(id)||!available(id))throw Error('项目标签已关闭');
    return path(id);
  }
  function saved(id){
    get(id);
    if(fresh.delete(id))return save();
    return list();
  }
  function existing(id){
    if(!names.has(id)||!available(id))throw Error('目标项目不存在');
    return path(id);
  }
  return {hasActive:()=>!!active,get,existing,list,register,name,select,close,discard,saved};
}
