import LoadingRing from './LoadingRing';
import Knowledge from './Knowledge';
import {t as uiText} from './i18n';
import {useState,useEffect} from 'react';
import {hostName} from './hostCatalog';
import {Button,Input,Field,Spinner,Select} from '@fluentui/react-components';
import {ArrowClockwise20Regular,ArrowLeft20Regular,FolderArrowUp20Regular,Box20Regular,FolderOpen20Regular,Add20Regular,Checkmark16Regular} from '@fluentui/react-icons';
import {t,localizeMessage} from './i18n';
import {bridge} from './api';
import PathField from './PathField';

type Source={key:string;local_id?:string|null;document?:string;name:string;revision:number;count:number;host:string;file:string};
type Library={items:Source[];folder:string;skipped:number};

type Props={
 mode:'new'|'open';change:(mode:'new'|'open')=>void;cancel:()=>void;
 items:{id:string;name:string;document?:string;kind?:string}[];open:string[];active:string;
 choose:(id:string)=>void;openLibrary:(key:string)=>void;external:()=>void;
 create:(name:string,host:string,path:string,key?:string)=>void;busy:boolean;error:string;
};
export default function ProjectStart({mode,change,cancel,items,open,active,choose,openLibrary,external,create,busy,error}:Props){
 const [name,setName]=useState('');
 const [library,setLibrary]=useState<Library>();
 const [key,setKey]=useState('');
 const [refresh,reload]=useState(0);
 const [scanning,setScanning]=useState(false);
 const [warning,setWarning]=useState('');
 const source=library?.items.find(item=>item.key===key);
 useEffect(()=>{
   const refreshOnReturn=()=>reload(n=>n+1);
   window.addEventListener('focus',refreshOnReturn);
   return ()=>window.removeEventListener('focus',refreshOnReturn);
 },[]);
 useEffect(()=>{
   let live=true;
   setScanning(true);setWarning('');
   bridge<Library>('project_library').then(next=>{
     if(!live)return;
     setLibrary(next);
     if(mode==='new'&&key&&!next.items.some(row=>row.key===key))setWarning(t('来源项目已变化，请重新选择'));
   }).catch(e=>{if(live){setLibrary(undefined);setWarning(String(e.message||e));}}).finally(()=>{if(live)setScanning(false);});
   return ()=>{live=false;};
 },[mode,refresh]);
 function selectSource(value:string){
   const item=library?.items.find(s=>s.key===value);
   const suggest=(s?:Source)=>s?t('{0} · 副本',s.name.slice(0,90)):'';
   if(!name.trim()||name===suggest(source))setName(suggest(item));
   setKey(value);setWarning('');
 }
 const [host,setHost]=useState('vanilla');
 const [path,setPath]=useState('');
 const [looking,setLooking]=useState(false);
 useEffect(()=>{
   if(host==='vanilla'||path)return;
   let live=true;setLooking(true);
   bridge<{path:string}>('find_'+host).then(r=>{if(live)setPath(r.path||'');}).catch(()=>{}).finally(()=>{if(live)setLooking(false);});
   return ()=>{live=false;};
 },[host]);
 useEffect(()=>{
  const back=(e:KeyboardEvent)=>{if(!e.defaultPrevented&&!document.querySelector('[data-knowledge-view]')&&open.length&&!busy&&e.key==='Escape')cancel();};
  window.addEventListener('keydown',back);return ()=>window.removeEventListener('keydown',back);
 },[busy,cancel,open.length]);
 const canCreate=!!name.trim()&&!busy&&(key?!!source&&!scanning:host==='vanilla'||(!looking&&(host!=='utt'||!!path.trim())));
 function submit(){if(canCreate)create(name.trim(),host,path.trim(),key);}
 const libraryButtons=<>
   <Button icon={<ArrowClockwise20Regular/>} disabled={busy||scanning} title={t('刷新项目列表')} aria-label={t('刷新项目列表')} onClick={()=>reload(x=>x+1)}/>
   {window.projectFiles?.library&&<Button icon={<FolderOpen20Regular/>} disabled={busy} aria-label={t('打开项目文件夹')} title={library?.folder||t('打开项目文件夹')} onClick={()=>void window.projectFiles!.library().catch(e=>setWarning(String(e.message||e)))}/>}
   <Knowledge disabled={busy}/>
 </>;
 const known=new Set(items.map(item=>item.id));
 const scanned=new Map(library?.items.filter(i=>i.local_id).map(i=>[i.local_id,i]));
 return <section className="project-start" aria-label={t('项目首页')}>
  <div className="window-titlebar">
   {!!open.length&&<Button appearance="subtle" aria-label={t('返回')} disabled={busy} onClick={cancel} icon={<ArrowLeft20Regular/>}/>}

  </div>
  <div className="start-canvas">
   <div className="start-center">
    <h1>{t('项目')}</h1>
    <div className="start-modes" role="group" aria-label={t('项目操作')}>
     <button type="button" disabled={busy} aria-pressed={mode==='new'} onClick={()=>change('new')}><Add20Regular/>{t('从零新建')}</button>
     <button type="button" disabled={busy} aria-pressed={mode==='open'} onClick={()=>change('open')}><FolderOpen20Regular/>{t('打开项目')}</button>
    </div>
    {mode==='new'?<div className="start-form">
     <Field label={t('项目名称')} required><Input size="large" autoFocus maxLength={100} value={name} placeholder={t('输入项目名称')} disabled={busy} onChange={(_,d)=>setName(d.value)} onKeyDown={e=>{if(canCreate&&e.key==="Enter"&&!e.nativeEvent.isComposing)submit();}}/></Field>
     <div className="start-library">
      <Field label={t('新建来源')}>
       <div className="start-library-controls">
        <Select data-project-source aria-label={t('新建来源')} value={key} disabled={busy||scanning} onChange={(_,d)=>selectSource(d.value)}>
         <option value="">{t('空白项目')}</option>
         {key&&!source&&<option value={key} disabled>{t('请重新选择来源')}</option>}
         {library?.items.map(i=><option key={i.key} value={i.key}>{i.file.startsWith('test/')?uiText("[测试]"):''}{i.name} · {i.host==='vanilla'?t('原版'):hostName(i.host)||i.host} · {t('{0} 个型号',i.count)} · R{i.revision}{library.items.some(x=>x!==i&&x.name===i.name&&x.revision===i.revision)?' · '+i.file.slice(-32):''}</option>)}
        </Select>
        {libraryButtons}
       </div>
      </Field>
      <small title={library?.folder}>{scanning?<><LoadingRing/> {t('正在读取项目文件夹…')}</>:source?t('复制已保存的型号、定位和项目依赖，原项目保持不变。'):t('已读取 {0} 个项目，可选择来源创建独立副本。',library?.items.length||0)}</small>
      {library?.folder&&<small className="library-location">{library.folder}</small>}
      {warning&&<small role="alert">{localizeMessage(warning)}</small>}
      {!!library?.skipped&&<small>{t('已跳过 {0} 个不可用的项目文件',library.skipped)}</small>}
     </div>
     {!key?<><Field label={t('项目依赖')} required>
      <div className="start-hosts" role="group" aria-label={t('项目依赖')}>
       {['vanilla','utt','kr','rt56','tech60'].map(id=><button type="button" key={id} data-host={id} disabled={busy} aria-pressed={host===id} onClick={()=>{if(host!==id){setPath('');setLooking(false);setHost(id);}}}>
        <span>{id==='vanilla'?t('原版'):hostName(id)}</span>{host===id&&<Checkmark16Regular/>}
       </button>)}
      </div>
     </Field>
     <small>{t('项目依赖决定补丁适用的游戏或 Mod。批量提取可另选任意来源。')}</small>
     {host!=='vanilla'&&host!=='utt'&&(looking?<Spinner size="tiny" label={t('自动查找 {0}',hostName(host))}/>:<PathField directory label={t('{0} 目录（可留空浏览内置链路）',hostName(host))} value={path} onChange={setPath}/>)}
     {host==='utt'&&(looking?<Spinner size="tiny" label={t('自动查找 UTT')}/>:<PathField directory required label={t('UTT 目录')} value={path} onChange={setPath}/>)}
     </>:source&&<div className="start-source-info">
       <strong>{source.name}</strong>
       <span>{source.host==='vanilla'?t('原版'):hostName(source.host)||source.host} · {t('{0} 个型号',source.count)} · R{source.revision}</span>
       <small>{source.file}</small>
     </div>}
     <Button size="large" appearance="primary" onClick={submit} disabled={!canCreate}>{key?t('创建独立副本'):t('创建项目')}</Button>
    </div>:<div className="project-library">
      <small>{t('可直接拖入 .sqlite、.sqlite3、.db 或 .sql 项目文件。')}</small>
      <div className="start-library-controls">
       <Button disabled={busy} icon={<FolderOpen20Regular/>} onClick={external}>{window.projectFiles?.openDocument?t('打开项目文件'):t('打开 SQLite 副本')}</Button>
       {libraryButtons}
      </div>
      {library&&<small className="library-location">{library.folder}</small>}
      {scanning&&<small><LoadingRing/> {t('正在读取项目文件夹…')}</small>}
      {warning&&<small role="alert">{localizeMessage(warning)}</small>}
      {!!library?.skipped&&<small>{t('已跳过 {0} 个不可用的项目文件',library.skipped)}</small>}
      {items.map(i=>{
       const row=scanned.get(i.id);
       const copies=items.filter(other=>other.name===i.name);
       const suffix=copies.length>1?' ('+(copies.indexOf(i)+1)+')':'';
       return <Button key={i.id} data-project-id={i.id} title={i.document||row?.file} appearance={i.id===active?'secondary':'subtle'} disabled={busy} icon={i.kind==='batch'?<FolderArrowUp20Regular/>:<Box20Regular/>} onClick={()=>choose(i.id)}>
        {i.name}{suffix}{i.document?' · '+i.document.split(/[\\/]/).pop():''}{open.includes(i.id)?' · '+t('已打开'):''}
       </Button>;
      })}
      {library?.items.filter(i=>(!i.local_id||!known.has(i.local_id))&&(!i.document||!items.some(tab=>tab.document===i.document))).map(i=><Button data-library-file={i.file} key={i.key} title={i.file} disabled={busy||scanning} appearance="subtle" icon={<Box20Regular/>} onClick={()=>openLibrary(i.key)}>
       {i.name} · {t('{0} 个型号',i.count)} · R{i.revision} · {i.file} · {i.document?t('打开项目文件'):t('以副本打开')}
      </Button>)}
      {!scanning&&!items.length&&!library?.items.length&&<small>{t('项目文件夹中暂无项目')}</small>}
    </div>}
    {busy&&<Spinner size="small"/>}
    {error&&<div role="alert" className="validation">{localizeMessage(error)}</div>}
   </div>
  </div>
 </section>;
}
