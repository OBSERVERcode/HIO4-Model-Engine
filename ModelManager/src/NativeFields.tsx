import LoadingRing from './LoadingRing';
import {t as uiText} from './i18n';
import {useUiLanguage} from './i18n';
import {captions,fieldText} from './DisplayMode';
import {useState,useEffect,useRef} from 'react';
import {useProjectBridge,type Row} from './api';
import type {Tier} from './GameBinding';
import type {NameFields} from './NameFields';
import './sourceTree.css';

export type Native={projects?:Record<string,Row>;translations:Record<string,Record<string,Row>>;units:Record<string,Row[]>;technologies:Record<string,Row>;equipments:Record<string,Row>;duplicate_archetypes:Record<string,Row>;sprites:Record<string,Row>;controls:Record<string,Row>;rules:Row[]};
type Props={view:string;setView:(v:'tree'|'source')=>void;native:Native;tier:Tier;tag:string;names:NameFields;language:string;revision:number;plugin:(jump:Jump)=>React.ReactNode};
type Jump=(v:Row)=>void;
const basename=(r:Row)=>r.path.split('/').pop();
function FileLink({node,jump}:{node:Row;jump:Jump}){
 return <button className="source-file" type="button" title={node.source+' · '+node.path+' · L'+node.line}
   onClick={e=>{e.preventDefault();e.stopPropagation();jump(node);}}>{node.source} · {basename(node)} · L{node.line}</button>
}
export function Branch({node,jump}:{node:Row;jump:Jump}){
 const children:Row[]=node.children||[];
 return <details className="source-node" data-branch={node.label}>
  <summary><span>{uiText(node.label)}</span><FileLink node={node} jump={jump}/></summary>
  <ul>{children.map((v,i)=><li key={i}><code>{v.code}</code>
   <button type="button" className="source-use" title={v.source+' · '+v.path+' · L'+v.line} onClick={()=>jump(v)}>{uiText(v.label)}</button>
  </li>)}</ul>
 </details>
}
function SourceViewer({item,revision,close}:{item:Row;revision:number;close:()=>void}){
 const en=useUiLanguage()==='en';
 const at=useRef<HTMLDivElement>(null);
 const bridge=useProjectBridge();
 const [line,setLine]=useState<number>(item.line);
 const [file,set]=useState<Row>();
 useEffect(()=>{
  const escape=(e:KeyboardEvent)=>{if(e.key==='Escape'&&!e.defaultPrevented)close()};
  window.addEventListener('keydown',escape);
  return ()=>window.removeEventListener('keydown',escape);
 },[close]);
 useEffect(()=>{
   let live=true;
   bridge<Row>('interface_source',{revision,source:item.source,path:item.path,line})
    .then(r=>{if(live)set(r)}).catch(e=>{if(live)set({error:e.message})});
   return ()=>{live=false;};
 },[line,bridge,revision,item]);
 useEffect(()=>{const row=at.current,body=row?.parentElement;if(row&&body)body.scrollTop=row.offsetTop-body.clientHeight/2;},[file]);
 return <section className="source-viewer" aria-label={en?"Source file":"查看来源文件"}>
  <header><strong>{basename(item)} · L{line}</strong><small>{item.source} · {en?"Read only":"只读"}</small><button onClick={close} aria-label={en?"Close source":"关闭来源文件"}>×</button></header>
  <div className="source-path">{file?.path||item.path}</div>
  {file?.error?<p role="alert">{file.error}</p>:!file?<p><LoadingRing/> {uiText("正在读取文件…")}</p>:<>
    <div className="source-body">{file.lines.map((v:string,i:number)=>{
       const n=file.start+i;
       return <div key={n} ref={line===n?at:null} aria-current={line===n?'location':undefined}><i>{n}</i><code>{v}</code></div>;
    })}</div>
    <footer><button disabled={file.start===1} onClick={()=>setLine(Math.max(1,line-170))}>{en?"Previous":"上一段"}</button>
    <button onClick={()=>setLine(item.line)}>{en?"Line "+item.line:uiText("回到第")+item.line+uiText("行")}</button>
    <button disabled={file.start+file.lines.length>file.total} onClick={()=>setLine(Math.min(file.total,line+170))}>{en?"Next":"下一段"}</button></footer>
  </>}
 </section>;
}
export default function FieldTree({view,setView,native:n,tier:t,tag,names,language,revision,plugin}:Props){
 const bridge=useProjectBridge();
 const [file,setFile]=useState<Row>();
 const en=useUiLanguage()==='en';
 function open(row:Row){setFile(row);setView('source')}
 const [shown,show]=useState(false);
 const [pools,set]=useState<Row[]>();
 const [error,warn]=useState('');
 const eq=t.equipment;
 useEffect(()=>{
   if(!shown)return;
   set(undefined);warn('');
   let live=true;
   bridge<Row[]>('interface_pools',{tag,equipment:eq,revision}).then(p=>{if(live)set(p)}).catch(e=>{if(live)warn(e.message)});
   return ()=>{live=false};
 },[shown,tag,eq,revision,bridge]);
 const nodes:Row[]=[];
 function add(v?:Row,label?:string){
    if(v?.path)nodes.push({...v,label:label||v.label});
 }
 const ship=t.role.includes('ship_hull');
 const designer=ship?'ship':t.role.includes('airframe')?'plane':t.role.includes('chassis')?'tank':'upgrade';
 add(n.technologies[t.technology]?.tree);
 for(const p of t.special||[])if(p.project!==t.technology||!p.viaTech)add(p.viaTech?n.technologies[p.project]?.tree:n.projects?.[p.project]?.tree);
 add(n.equipments[t.base]?.tree,t.base===eq?'装备':'基础装备');
 if(eq!==t.base)add(n.equipments[eq]?.tree);
 add(n.duplicate_archetypes[t.role]?.tree);
 if(t.family!==eq&&t.family!==t.base)add(n.equipments[t.family]?.tree,fieldText('archetype'));
 for(const u of n.units[t.role]||[])add(u.tree,'作战单位 · '+u.name);
 add(n.controls[t.technology.startsWith('sp_')?'special':'tech'],'科研界面');
 add(n.controls[ship?'navy':'army'],'生产界面');
 add(n.controls[designer],designer==='upgrade'?'普通改型':'设计器');
 add(n.controls.icon,'图标选择');
 add(n.controls.model,'模型选择');
 for(const [id,title] of [[t.technology,'科研图标'],[eq,'装备图标']]){
    const key=['GFX_'+tag+'_'+id+'_medium','GFX_'+id+'_medium','GFX_'+tag+'_'+id,'GFX_'+id].find(k=>n.sprites[k]?.tree);
    if(key)add(n.sprites[key].tree,title);
 }
 const labels=new Map<string,string>();
 const fields=captions.map((_,i)=>i?fieldText('Name'+i):'');
 names.nativeRefs.forEach((r,i)=>{for(const k of r.path.split(' → '))if(k&&!labels.has(k))labels.set(k,fields[i]);});
 for(const base of [t.technology,eq,t.names.prefill].filter(Boolean)){
    for(const prefix of [tag+'_',''])for(const suffix of ['','_short']){
       const k=prefix+base+suffix;
       if(!labels.has(k))labels.set(k,(prefix?'国家':'通用')+(suffix?'短名':'全名'));
    }
 }
 const loc=new Map<string,Row[]>();
 for(const [k,label] of labels){
    const line=n.translations[language][k];if(!line?.path)continue;
    const group=line.source+line.path;
    if(!loc.has(group))loc.set(group,[]);
    loc.get(group)!.push({...line,label});
 }
 for(const rows of loc.values())add({...rows[0],children:rows},'本地化');
 return <div className="source-tree">
   <div hidden={view!=='tree'}><details data-script-index onToggle={e=>{if(e.currentTarget.open)show(true)}}>
    <summary>{en?"Host definitions":"原版机制"}</summary>
    {nodes.map((v,i)=><Branch node={v} key={v.path+v.line+i} jump={open}/>)}
    {shown&&!pools&&!error&&<LoadingRing/>}
    {Array.from(new Set(pools?.map(p=>p.source+'/'+p.path+'/'+p.label))).map(key=>{
      const group=pools!.filter(p=>p.source+'/'+p.path+'/'+p.label===key);
      return <Branch node={{...group[0],children:group.flatMap(p=>p.children)}} key={key} jump={open}/>;
    })}
    {error&&<small role="alert">{error}</small>}
   </details>
   <details data-plugin-index><summary>{en?"Plugin rules":"插件机制"}</summary>
    {n.rules.map((v,i)=><Branch node={v} key={i} jump={open}/>)}
    {plugin(open)}
   </details>
   </div>
   <div hidden={view!=='source'}>
    {file?<SourceViewer key={[file.source,file.path,file.line].join('/')} item={file} revision={revision} close={()=>{setFile(undefined);setView('tree')}}/>:
      <button onClick={()=>setView('tree')}>{en?'Choose a file in the field tree':'前往字段树选择来源文件 →'}</button>}
   </div>
 </div>
}
