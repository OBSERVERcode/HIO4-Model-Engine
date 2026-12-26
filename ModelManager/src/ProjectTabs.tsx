import Knowledge from './Knowledge';
import ProjectStart from './ProjectStart';
import {useState,useEffect,useEffectEvent,useLayoutEffect,useRef,useCallback,createContext,useContext} from 'react';
import {Menu,MenuTrigger,MenuPopover,MenuList,MenuItem,MenuDivider,Button, Dialog,DialogSurface,DialogBody,DialogTitle,DialogContent,DialogActions,Spinner} from '@fluentui/react-components';
import {Warning20Filled,FolderArrowUp16Regular,Add20Regular,Dismiss16Regular,Box16Regular,Save20Regular,SaveCopy20Regular,FolderOpen20Regular} from '@fluentui/react-icons';
import {ProjectId,ProjectActive,useProjectId,bridge,openProject,type Row} from './api';
import {t,localizeMessage} from './i18n';
import App from './App';
import './projectTabs.css';

type Operation='refresh'|'reload'|'save'|'copy'|'show'|'backups';
type Handler=(copy:boolean,recovery?:boolean)=>Promise<Row|boolean>;
declare global {
 interface Window{
  projectFiles?:{openDropped?:(file:File)=>Promise<Tabs>;openDocument?:()=>Promise<Tabs|null>;saveKnowledge:()=>Promise<string|null>;knowledge:()=>Promise<string>;library:()=>Promise<string>;backups:(id:string)=>Promise<string>;copy:(id:string,changes?:Row)=>Promise<string|null>;show:(id:string)=>Promise<string>};
  projectQuit?:{listen:(callback:()=>void)=>()=>void;accept:()=>void};
 }
}
type Tabs={fresh:string[];items:{id:string;name:string;document?:string;kind?:'batch';origin?:string}[];active:string;open:string[]};
const sessionRoot=(id:string)=>document.getElementById('session-'+id);
function dirty(id:string){
 return !!sessionRoot(id)?.querySelector('[data-project-dirty="true"],[data-panel-edited="true"]');
}
type Request={kind:'recover'|'new'|'open'|'close';source:string};
const Space=createContext<{
 markSaved:(id:string)=>Promise<void>;register:(key:string,handler:Handler)=>()=>void;
 fileAction:(id:string,op:Operation,closing?:boolean)=>Promise<boolean|void>;
 tabs:Tabs;modified:string[];busy:boolean;request:(r:Request)=>void;choose:(id:string)=>void;
 rename:(id:string,name:string)=>void;close:(id:string)=>void;
}>(null!);
export const useSpace=()=>useContext(Space);
export function useSaveHandler(scope:'main'|'draft',handler:Handler){
 const {register}=useSpace(),id=useProjectId();
 useLayoutEffect(()=>register(id+'/'+scope,handler),[register,id,scope,handler]);
}
function notify(text:string,intent='success'){
 window.dispatchEvent(new CustomEvent('hio4-notice',{detail:{text,intent}}));
}
async function session<T=Tabs>(action='list',id?:string,token?:string):Promise<T>{
 const res=await fetch('/api/tabs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,id,token})});
 const data=await res.json();
 if(!data.ok)throw Error(data.error);
 return data.result;
}

export function ProjectTabs({disabled}:{disabled:boolean}){
 const {tabs,modified,busy,request,choose,close,fileAction}=useSpace();
 const source=tabs.active;
 const current=useRef<HTMLDivElement>(null);
 const tablist=useRef<HTMLDivElement>(null);
 useLayoutEffect(()=>{
   const list=tablist.current!;
   function measure(){
     if(!list.clientWidth)return;
     current.current?.scrollIntoView({block:'nearest',inline:'nearest'});
   }
   measure();
   const observer=new ResizeObserver(measure);
   observer.observe(list);
   return ()=>observer.disconnect();
 },[source,tabs.open.length]);
 const locked=disabled||busy;
 return <div className="project-strip">
   <div ref={tablist} className="project-tabs" role="tablist" aria-label={t('项目标签')} onWheel={e=>{if(e.deltaY)e.currentTarget.scrollLeft+=e.deltaY;}}>
   {tabs.open.map((id,i)=>{
    const tab=tabs.items.find(x=>x.id===id)!;
    const empty=tabs.fresh.includes(id)&&tab.name==='新项目';
    const title=tab.kind==='batch'?tab.name.replace(/^批量导入 · /,()=>t('批量导入 ·')+' '):empty?t('新项目'):tab.name;
    const copies=tabs.items.filter(x=>x.name===tab.name);
    const suffix=copies.length===1?'':' ('+(copies.findIndex(x=>x.id===id)+1)+')';
    const name=title+suffix;
    const active=id===source;
    return <Menu key={id} openOnContext><MenuTrigger disableButtonEnhancement>
    <div className={'project-tab'+(active?' active':'')} ref={active?current:null}>
     <button type="button" role="tab" aria-selected={active} disabled={locked} title={[name,tab.document,modified.includes(id)?t('未保存'):''].filter(Boolean).join(' · ')} onClick={()=>choose(id)}
      onKeyDown={e=>{if(!locked&&['ArrowLeft','ArrowRight'].includes(e.key)){
       e.preventDefault();choose(tabs.open[(i+(e.key==='ArrowLeft'?-1:1)+tabs.open.length)%tabs.open.length]);
      }}}>{tabs.items.find(i=>i.id===id)?.kind==='batch'?<FolderArrowUp16Regular/>:<Box16Regular/>}<span>{title}</span>{modified.includes(id)&&<i className="unsaved-dot" title={t('未保存')} role="img" aria-label={t('未保存')}/>}{suffix&&<span className="tab-copy">{suffix}</span>}</button>
     <button className="close-project" disabled={locked} title={t('关闭项目标签')} aria-label={t('关闭项目标签')+' '+name} onClick={()=>close(id)}><Dismiss16Regular/></button>
    </div></MenuTrigger>
    <MenuPopover><MenuList>
     <MenuItem icon={<Save20Regular/>} disabled={locked} onClick={()=>void fileAction(id,'save')}>{t('保存')}</MenuItem>
     <MenuItem icon={<SaveCopy20Regular/>} disabled={locked} onClick={()=>void fileAction(id,'copy')}>{t('另存为…')}</MenuItem>
     {tab.document&&<MenuItem disabled={locked} onClick={()=>void fileAction(id,'reload')}>{t('从文件重新加载')}</MenuItem>}
     <MenuItem data-recover icon={<SaveCopy20Regular/>} disabled={locked} onClick={()=>request({kind:'recover',source:id})}>{t('从备份恢复副本…')}</MenuItem>
     <MenuItem icon={<FolderOpen20Regular/>} disabled={locked} onClick={()=>void fileAction(id,'backups')}>{t('打开自动备份目录')}</MenuItem>
     <MenuItem icon={<FolderOpen20Regular/>} disabled={locked} onClick={()=>void fileAction(id,'show')}>{t('打开本地文件位置')}</MenuItem>
     <MenuDivider/>
     <MenuItem icon={<Dismiss16Regular/>} disabled={locked} onClick={()=>close(id)}>{t('关闭标签')}</MenuItem>
    </MenuList></MenuPopover></Menu>;
   })}
   </div>
   <Knowledge disabled={locked}/>
   <Button size="small" appearance="subtle" disabled={locked} icon={<Add20Regular/>} title={t('新建项目')} aria-label={t('新建项目')} onClick={()=>request({kind:'new',source})}/>
 </div>;
}

export default function Workspace(props:{mode:string;onMode:(value:string)=>void}){
 const [tabs,setTabs]=useState<Tabs|null>(null);
 const [visited,setVisited]=useState<Record<string,boolean>>({});
 const [reloads,reload]=useState<Record<string,number>>({});
 const [pending,setPending]=useState<Record<string,boolean>>({});
 const [warning,setWarning]=useState<{id:string;text:string}>();
 const [modified,setModified]=useState<string[]>([]);
 useLayoutEffect(()=>{
   if(!tabs)return;
   const update=()=>{const next=tabs.open.filter(changed);
     setModified(old=>old.join()===next.join()?old:next);
   };
   const observer=new MutationObserver(update);
   for(const id of tabs.open){
     const root=sessionRoot(id);
     if(root)observer.observe(root,{attributes:true,childList:true,subtree:true,
       attributeFilter:['data-project-dirty','data-panel-edited','data-has-content']});
   }
   update();
   return ()=>observer.disconnect();
 },[tabs,visited,reloads,pending]);
 type BackupList={verified:boolean;rows:{time:number;autosave?:boolean;name:string;revision:number;error?:string;token:string}[]};
 const [backups,setBackups]=useState<BackupList>();
 const [dialog,setDialog]=useState<Request|null>(null);
 const [error,setError]=useState(''),[busy,setBusy]=useState(false);
 const file=useRef<HTMLInputElement>(null);
 const lock=useRef(false);
 const handlers=useRef(new Map<string,Handler>());
 const register=useCallback((key:string,handler:Handler)=>{
  handlers.current.set(key,handler);
  return ()=>{handlers.current.delete(key);};
 },[]);
 const quitQueue=useRef<string[]>([]);
 const lastBackup=useRef(new Map<string,string>());
 const savingBackup=useRef(false);
 const autosave=useEffectEvent(async()=>{
     if(!tabs||lock.current||savingBackup.current||dialog)return;
     savingBackup.current=true;
     try{
       for(const id of tabs.open){
         if(lock.current)return;
         const root=sessionRoot(id);
         if(!root||!dirty(id)){lastBackup.current.delete(id);continue;}
         if(root.querySelector('[data-project-busy=true]'))continue;
         const handler=handlers.current.get(id+'/draft')||handlers.current.get(id+'/main');
         if(!handler)continue;
         try{
           // Build the same validated payload as Save As, without committing or moving the checkpoint.
           const changes=await handler(true,true);
           if(!changes||typeof changes!=='object')continue;
           const bytes=new TextEncoder().encode(JSON.stringify(changes));
           const signature=new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)).join('.');
           if(lock.current||!sessionRoot(id)||!dirty(id)||lastBackup.current.get(id)===signature)continue;
           await bridge('project_autosave',{changes},id);
           lastBackup.current.set(id,signature);
         }catch(e){
           const reason=e instanceof Error?e.message:String(e);
           if(lastBackup.current.get(id)!==reason)notify(t('自动保存未完成 · {0} · {1}',tabs.items.find(x=>x.id===id)?.name||id,localizeMessage(reason)),'error');
           lastBackup.current.set(id,reason);
         }
       }
     }finally{savingBackup.current=false;}
 });
 useEffect(()=>{
   const timer=window.setInterval(()=>void autosave(),30000);
   return ()=>window.clearInterval(timer);
 },[]);
 function changed(id:string){
   const node=document.getElementById('session-'+id);
   if(!node)return !!tabs?.fresh.includes(id);
   return !!pending[id]||dirty(id)||
    !!(tabs?.fresh.includes(id)&&node?.querySelector('[data-has-content="true"]'));
 }
 async function exitClean(){
   lock.current=true;setBusy(true);
   try{
     // Saved and discarded tabs may have changed during the sequence.
     let now=await session();
     for(const id of now.open)if(now.fresh.includes(id)&&!changed(id))now=await session('discard',id);
     apply(now);
     window.projectQuit?.accept();
   }catch(e){setError(String(e));setDialog(null);}
   finally{lock.current=false;setBusy(false);}
 }
 useEffect(()=>window.projectQuit?.listen(()=>{
   if(!tabs){window.projectQuit?.accept();return;}
   if(lock.current||dialog?.kind==='close')return;
   if(document.querySelector('[data-confirm-removal],[data-editor-prompt]'))return;
   const ids=tabs.open.filter(changed);
   if(tabs.open.some(id=>document.getElementById('session-'+id)?.querySelector('[data-project-busy="true"]'))){
     notify(t('请等待当前操作完成'),'error');return;
   }
   if(!ids.length){void exitClean();return;}
   quitQueue.current=ids;
   request({kind:'close',source:ids[0]});
 }),[tabs,dialog,pending]);
 const rename=useCallback((id:string,value:string)=>setTabs(old=>old?{...old,items:old.items.map(x=>x.id===id?{...x,name:value}:x)}:old),[]);
 function apply(next:Tabs,prepare=false){
   setVisited(prev=>Object.fromEntries(next.open.filter(id=>id===next.active||id in prev).map(id=>[id,prev[id]??prepare])));
   setTabs(next);setDialog(null);
 }
 async function run(task:()=>Promise<Tabs>,prepare=false){
  if(lock.current)return;
  lock.current=true;setBusy(true);setError('');
  try{apply(await task(),prepare);}
  catch(e){setError(e instanceof Error?e.message:String(e));}
  finally{lock.current=false;setBusy(false);}
 }
 useEffect(()=>{void run(()=>session());},[]);
 type Status={local?:boolean;changed?:boolean;missing?:boolean};
 const currentFile=tabs?.items.find(i=>i.id===tabs.active)?.document;
 function resetView(id:string,local=false){
   setPending(prev=>({...prev,[id]:local}));
   setWarning(prev=>prev?.id===id?undefined:prev);
   reload(prev=>({...prev,[id]:(prev[id]||0)+1}));
 }
 async function readDocument(id:string,manual=false){
   const root=sessionRoot(id);
   if(!root||lock.current||root.querySelector('[data-project-busy=true]'))return;
   if(dirty(id)||(!manual&&pending[id]))throw Error(t('请先另存或放弃本地修改'));
   lock.current=true;root.inert=true;setBusy(true);
   try{
     const result=manual?await session<{tabs:Tabs;local:boolean}>('project_refresh',id)
       :{tabs:await session('document_reload',id),local:false};
     setTabs(result.tabs);resetView(id,result.local);
     notify(manual?t('已刷新当前项目'):t('已从文件重新加载项目'));
   }finally{root.inert=false;lock.current=false;setBusy(false);}
 }
 useEffect(()=>{
   const id=tabs?.active;
   if(!id||!currentFile||dialog)return;
   let gone=false,checking=false;
   async function check(){
     if(gone||checking||lock.current||document.hidden||!id)return;
     checking=true;
     try{
       const info=await session<Status>('document_status',id);
       if(gone||lock.current)return;
       const root=sessionRoot(id);
       if(!root||root.querySelector('[data-project-busy=true]'))return;
       if(info.local&&!pending[id])setPending(prev=>({...prev,[id]:true}));
       if(!info.changed){setWarning(prev=>prev?.id===id?undefined:prev);return;}
       if(info.missing||info.local||dirty(id)||pending[id]){
         const text=info.missing?t('项目文件已移动或删除，请另存为新文件'):t('项目文件已在外部更改，本地修改已保留。请另存为新文件或关闭时放弃本地修改。');
         setWarning({id,text});return;
       }
       if(!document.querySelector('[role=dialog]')&&!root.querySelector('input:focus,textarea:focus,[contenteditable=true]:focus'))await readDocument(id);
     }catch(e){if(!gone)setWarning({id,text:String(e)});}
     finally{checking=false;}
   }
   void check();
   const timer=window.setInterval(check,4000);
   window.addEventListener('focus',check);document.addEventListener('visibilitychange',check);
   return ()=>{gone=true;window.clearInterval(timer);window.removeEventListener('focus',check);document.removeEventListener('visibilitychange',check);};
 },[tabs?.active,currentFile,dialog,pending,reloads]);
 useEffect(()=>{
   function shortcut(e:KeyboardEvent){
    if(e.defaultPrevented||e.isComposing)return;
    if(dialog?.kind==='close'&&!lock.current&&!e.altKey&&!e.ctrlKey&&!e.metaKey&&!e.repeat){
      if(e.key.toLowerCase()==='s'){e.preventDefault();saveClosing(dialog.source);}
      if(e.key.toLowerCase()==='n'){e.preventDefault();void discard(dialog.source);}
      return;
    }
    if(!tabs||!e.ctrlKey||e.altKey||lock.current||dialog||document.querySelector('[role=dialog]'))return;
    if(e.key.toLowerCase()==='w'&&tabs.active&&!e.shiftKey){
      e.preventDefault();if(!e.repeat)close(tabs.active);return;
    }
    if(e.key.toLowerCase()==='s'&&tabs.active){
      e.preventDefault();void fileAction(tabs.active,e.shiftKey?'copy':'save');return;
    }
    if(e.key==='Tab'&&tabs.open.length>1){
     e.preventDefault();
     const idx=tabs.open.indexOf(tabs.active);
     choose(tabs.open[(idx+(e.shiftKey?-1:1)+tabs.open.length)%tabs.open.length]);
    }
   }
   function unload(e:BeforeUnloadEvent){
     if(!window.projectQuit&&tabs?.open.some(changed)){e.preventDefault();e.returnValue=true;}
   }
   window.addEventListener('keydown',shortcut);
   window.addEventListener('beforeunload',unload);
   return ()=>{window.removeEventListener('keydown',shortcut);window.removeEventListener('beforeunload',unload);};
 });
 useEffect(()=>{
   function drag(e:DragEvent){
     if(e.defaultPrevented||!e.dataTransfer?.types.includes('Files'))return;
     e.preventDefault();
     e.dataTransfer.dropEffect='copy';
   }
   function drop(e:DragEvent){
     if(e.defaultPrevented||!e.dataTransfer?.files.length)return;
     e.preventDefault();
     if(!tabs||lock.current||document.querySelector('[role=dialog]'))return;
     const files=Array.from(e.dataTransfer.files);
     if(!files.every(f=>/\.(sqlite3?|db|sql)$/i.test(f.name))){
       setError(t('请拖入 SQLite 项目或 .sql 项目备份'));return;
     }
     void run(async()=>{
       let next=tabs;
       for(const f of files){
         if(window.projectFiles?.openDropped)next=await window.projectFiles.openDropped(f);
         else{await openProject(f);next=await session();}
         // Keep previously opened tabs visible if a later file fails.
         apply(next);
       }
       return next;
     });
   }
   window.addEventListener('dragover',drag);
   window.addEventListener('drop',drop);
   return ()=>{window.removeEventListener('dragover',drag);window.removeEventListener('drop',drop);};
 },[tabs]);
 if(!tabs)return error?<div role="alert">{error}</div>:<Spinner label={t('读取项目')}/>;
 const active=tabs.active;
 function request(r:Request){
   if(lock.current)return;
   setError('');setDialog(r);
   if(r.kind==='recover'){
     lock.current=true;setBusy(true);setBackups(undefined);
     void session<BackupList>('backup_list',r.source).then(setBackups).catch(e=>setError(String(e)))
       .finally(()=>{lock.current=false;setBusy(false)});
   }
 }
 function choose(id:string){if(id!==active)void run(()=>session('select',id));else {setDialog(null);setError("");}}
 function close(id:string){
  if(document.getElementById('session-'+id)?.querySelector('[data-project-busy="true"]')){
   notify(t('请等待当前操作完成'),'error');return;
  }
  quitQueue.current=[];
  if(changed(id))request({kind:'close',source:id});
  else void discard(id);
 }
 function saveClosing(id:string){
   void fileAction(id,tabs!.fresh.includes(id)?'copy':'save',true);
 }
 async function finishClose(id:string,discardFresh=false){
   const next=discardFresh&&tabs!.fresh.includes(id)?await session('discard',id):null;
   if(next)apply(next);
   if(quitQueue.current.length){
    quitQueue.current.shift();
    if(!quitQueue.current.length)await exitClean();
    else {setError('');setDialog({kind:'close',source:quitQueue.current[0]});}
    return;
   }
   if(!next)apply(await session('close',id));
 }
 async function fileAction(id:string,op:Operation,closing=false){
   if(lock.current)return;
   if(op==='reload'||op==='refresh'){
     try{await readDocument(id,op==='refresh');}catch(e){notify(localizeMessage(e instanceof Error?e.message:String(e)),'error');}
     return;
   }
   lock.current=true;setBusy(true);setError('');
   try{
    if(op!=='save'&&!window.projectFiles)throw Error(t('请在桌面应用中操作'));
    if(op==='backups'){await window.projectFiles!.backups(id);return;}
    if(op==='show'){await window.projectFiles!.show(id);return;}
    const tab=tabs!.items.find(item=>item.id===id);
    const copy=op==='copy'||(tabs!.fresh.includes(id)&&tab?.kind!=='batch'&&!!window.projectFiles);
    if(!copy&&tab?.document&&(await session<Status>('document_status',id)).changed)
      throw Error(t('项目文件已在外部更改。请重新加载或另存为新文件。'));
    const handler=handlers.current.get(id+'/draft')||handlers.current.get(id+'/main');
    const changes=handler?await handler(copy):copy?{}:await bridge('check_saved',{},id);
    if(changes===false){
     if(closing){quitQueue.current=[];setDialog(null);}
     notify(t('请在编辑面板确认结果后再关闭'));return;
    }
    if(copy){
      const dest=await window.projectFiles!.copy(id,typeof changes==='object'?changes:{});
      if(!dest)return;
      setTabs(await session('saved',id));
      if(tab?.kind!=='batch')resetView(id);
      notify(t('项目已另存到 {0}',dest));
    }else{
      // Applied changes are still local until the atomic document write succeeds.
      if(tab?.document)setPending(prev=>({...prev,[id]:true}));
      setTabs(await session(tab?.document?'document_save':'saved',id));
      setPending(prev=>({...prev,[id]:false}));
      setWarning(prev=>prev?.id===id?undefined:prev);
      notify(t('项目已保存'));
    }
    if(closing)await finishClose(id);
    return true;
   }catch(e){
    const msg=e instanceof Error?e.message:String(e);
    if(closing)setError(msg);else notify(msg,'error');
   }finally{lock.current=false;setBusy(false);}
 }
 async function discard(id:string){
   if(lock.current)return;
   lock.current=true;setBusy(true);
   try{
     const shell=sessionRoot(id)?.querySelector<HTMLElement>('.shell[data-project-modified=true]');
     const linked=tabs!.items.find(item=>item.id===id)?.document;
     if(linked&&changed(id)){
       await session('document_discard',id);
       resetView(id);
     }else if(shell&&!tabs!.fresh.includes(id)){
       await bridge('discard_changes',{revision:Number(shell.dataset.projectRevision),checkpoint:Number(shell.dataset.savedRevision)},id);
     }
     // A later tab may cancel quitting. Never leave discarded drafts mounted.
     if(quitQueue.current.length>1&&!tabs!.fresh.includes(id))reload(prev=>({...prev,[id]:(prev[id]||0)+1}));
     await finishClose(id,true);
   }
   catch(e){setError(e instanceof Error?e.message:String(e));}
   finally{lock.current=false;setBusy(false);}
 }
 function create(name:string,host_kind:string,host_path:string,key?:string){
  void run(async()=>{
   if(key)await bridge('from_project',{name,key},active);
   else await bridge('init',{name,host_kind,host_path:host_kind==='vanilla'?'':host_path},active);
   return session();
  });
 }
 const kind=dialog?.kind??(!tabs.open.length?'new':undefined);
 const start=kind==='open'||kind==='new';
 const cancel=()=>{quitQueue.current=[];setDialog(null);setError('');};
 return <Space.Provider value={{tabs,modified,busy,markSaved:async id=>setTabs(await session('saved',id)),request,choose,rename,close,fileAction,register}}>
  {start&&<ProjectStart mode={kind} change={kind=>request({kind,source:active})} cancel={cancel}
    {...tabs} choose={choose} openLibrary={key=>void run(()=>bridge<Tabs>('open_library',{key}))} external={()=>{const pick=window.projectFiles?.openDocument;
      if(!pick){file.current?.click();return;}
      void run(async()=>await pick()||tabs);
    }} create={create} busy={busy} error={error}/>}
  {!start&&warning?.id===active&&<div role="alert" className="document-warning">{warning.text}
   <Button size="small" disabled={busy} onClick={()=>void fileAction(active,'copy')}>{t('另存为…')}</Button></div>}
  {tabs.open.filter(id=>id in visited).map(id=>
   <ProjectId.Provider key={id} value={id}><ProjectActive.Provider value={!start&&id===active}>
    <div id={'session-'+id} hidden={start||id!==active} style={{height:'100%'}}>
     <App key={reloads[id]||0} {...props} prepare={tabs.items.find(item=>item.id===id)?.kind==='batch'}/>
    </div>
   </ProjectActive.Provider></ProjectId.Provider>)}
  <input hidden ref={file} type="file" accept=".sqlite,.db,.sqlite3,.sql" onChange={e=>{
   const f=e.target.files?.[0];e.target.value='';
   if(f)void run(async()=>{await openProject(f);return session();});
  }}/>
  {!start&&(dialog||error)&&<Dialog open onOpenChange={(_,d)=>{if(!d.open&&!busy)cancel();}}>
   <DialogSurface className="dialog-compact save-prompt"><DialogBody>
    <DialogTitle action={<Button appearance="subtle" aria-label={t('关闭')} icon={<Dismiss16Regular/>} disabled={busy} onClick={cancel}/>}>
      {kind==='close'?<span className="prompt-heading"><Warning20Filled/>{t('是否保存文档？')}</span>:kind==='recover'?t('从备份恢复副本'):t('打开项目')}
    </DialogTitle>
    <DialogContent>
     {dialog?.kind==='close'&&<>{t('是否保存对')} &quot;<strong style={{overflowWrap:'anywhere'}}>{tabs.items.find(i=>i.id===dialog.source)?.name}</strong>&quot; {t('的更改？')}
       {!tabs.fresh.includes(dialog.source)&&sessionRoot(dialog.source)?.querySelector('.shell[data-project-modified=true]')&&
        <p>{t("不保存将撤回上次保存项目以来的所有修改，包括已确认的删除。")}</p>}
       </>}
     {dialog?.kind==='recover'&&<>
      <p>{t('将在新标签中打开副本，保留当前项目和原备份。外部模型文件仍需原目录。')}</p>
      {backups&&!backups.verified&&<p role="alert">{t('当前项目无法读取，请核对备份名称和修订。')}</p>}
      {backups&&!backups.rows.length&&<p>{t('还没有自动备份。')}</p>}
      {backups?.rows.map((row,i)=><div key={i} style={{marginBottom:10,overflowWrap:'anywhere'}}>
       <small>{row.autosave&&t('定时自动保存')+' · '}{new Date(row.time).toLocaleString()}</small>
       {row.error?<div role="alert">{row.error}</div>:<div className="cardhead">
        <span>{row.name} · {t('修订 {0}',row.revision)}</span>
        <Button data-restore={i} disabled={busy} onClick={()=>void run(()=>session('backup_restore',dialog.source,row.token))}>{t('恢复为副本')}</Button>
       </div>}
      </div>)}
     </>}
     {busy&&<Spinner size="small"/>}
     {error&&<div role="alert" className="validation">{localizeMessage(error)}</div>}
    </DialogContent>
    <DialogActions position="end">
     {dialog&&kind==='close'&&<>
       <Button disabled={busy} appearance="primary" onClick={()=>saveClosing(dialog.source)}>{t('保存(S)')}</Button>
       <Button disabled={busy} onClick={()=>void discard(dialog.source)}>{t('不保存(N)')}</Button>
     </>}
     <Button disabled={busy} onClick={cancel}>{t('取消')}</Button>
    </DialogActions>
   </DialogBody></DialogSurface>
  </Dialog>}
 </Space.Provider>;
}
