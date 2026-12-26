import LoadingRing from './LoadingRing';
import {useProjectId} from './api';
import {t,uiLanguage,localizeMessage} from './i18n';
import {useEffect,useState,type ReactNode} from 'react';
import {Copy16Regular} from '@fluentui/react-icons';
import {useProjectBridge,type Row} from './api';
import './registrationTree.css';

let pending:{key:string,value:Promise<Row>}|undefined;
function readPlan(bridge:ReturnType<typeof useProjectBridge>,key:string,revision:number) {
 if(pending?.key!==key) pending={key,value:bridge<Row>('registration_tree',{revision}).catch(e=>{
   if(pending?.key===key)pending=undefined;
   throw e;
 })};
 return pending.value;
}

function FileLink({file,label}:{file?:Row,label?:string}){
 const [status,setStatus]=useState('');
 const path=file?.path;
 useEffect(()=>{if(status){const id=setTimeout(()=>setStatus(''),1800);return ()=>clearTimeout(id)}},[status]);
 if(!path)return label?<strong>{label}</strong>:null;
 return <button type="button" className="rt-file" title={path} aria-label={t('复制路径')+' '+path} onClick={async e=>{
    e.stopPropagation();e.preventDefault();
    try {await navigator.clipboard.writeText(path);setStatus(t('已复制'))} catch {setStatus(t('复制失败'))}
 }}><span>{label||path.split(/[\\/]/).pop()}{file?.line?' · L'+file.line:''}</span><Copy16Regular/><small role="status">{status}</small></button>
}
function Entry({type,children,file}:{type:'引用'|'新增'|'覆盖',children:ReactNode,file?:Row}){
 return <li><div className="rt-code" data-kind={type}><b>{t(type)}</b><code>{children}</code></div><FileLink file={file}/></li>
}
function Group({label,children,open=true}:{label:ReactNode,children:ReactNode,open?:boolean}){
 return <li><details open={open}><summary>{label}</summary><ul>{children}</ul></details></li>
}
function targetFile(plan:Row,path?:string){
 const base=plan.standalone?plan.dest:plan.host;
 return path&&base?{path:base.replace(/[\\/]$/,'')+'\\'+path.replaceAll('/','\\')}:undefined;
}
function Target({r,plan,chain}:{r:Row,plan:Row,chain:Row[]}){
 const def=chain.find(x=>x.name===r.clone);
 const cloneFile=def&&plan.standalone&&plan.dest&&def.path.startsWith(plan.host+'\\')?
   {...def,path:plan.dest+def.path.slice(plan.host.length)}:def;
 return <Group label={<><FileLink file={r.tech} label={r.t+' · '+r.y+' · '+r.h}/><small>{r.main?t('年代默认'):t('附加外观')}</small></>}>
  <Group label={t('科技与装备')}>
   <Entry type="引用" file={r.tech}>{r.te}</Entry>
   {r.hidden&&<Entry type="新增" file={r.unlock}>{r.hidden} → enable_equipments = {'{ '+r.grant+' }'}</Entry>}
   {r.main&&<Entry type="覆盖" file={r.base}>{r.k} → visual_level = {r.level} <small>{t('原值')} {r.vl}</small></Entry>}
   {r.origin&&<Entry type="引用" file={r.duplicate}>duplicate_archetypes · {r.origin} → {r.grant}</Entry>}
   {r.grant!==r.h&&<Entry type="新增" file={r.picker}>{r.origin||r.grant}<br/>visual_level = {r.level}<br/>is_buildable = no</Entry>}
  </Group>
  <Group label={t('模型绑定')}>
   <Entry type="新增" file={r.alias}>name = "{r.aliasname}"</Entry>
   <Entry type="引用" file={cloneFile}>clone = "{r.clone}"</Entry>
  </Group>
  <Group label={t('图标与本地化')}>
   {['production_gfx','gallery_gfx'].map(k=>r[k]&&(k==='production_gfx'||r[k]!==r.production_gfx)&&<Group key={k} label={k==='production_gfx'?t('生产图标'):t('设计器图标')}>
    <Entry type={r[k+'_kind']} file={r[k+'_file']}>name = "{r[k]}"</Entry>
    <Entry type="引用" file={targetFile(plan,k==='production_gfx'?r.production_texture:r.icon)}>texturefile = "{k==='production_gfx'?r.production_texture:r.icon}"</Entry>
   </Group>)}
   <Entry type="新增" file={r.loc}>{r.t}_{r.nk} · {uiLanguage()==='en'?r.title_en||r.name:r.title}</Entry>
  </Group>
 </Group>
}

export function RegistrationTree({model,project,children}:{model:Row,project:Row,children:ReactNode}){
 const projectId=useProjectId();
 const bridge=useProjectBridge();
 const [plan,setPlan]=useState<Row>();
 const [retry,setRetry]=useState(0);
 const key=JSON.stringify([projectId,project.project_uid,project.revision,retry]);
 useEffect(()=>{
   let active=true;setPlan(undefined);
   const timer=setTimeout(()=>readPlan(bridge,key,project.revision).then(p=>{if(active)setPlan(p)})
    .catch(e=>{if(active)setPlan({error:String(e)})}),180);
   return ()=>{active=false;clearTimeout(timer)};
 },[key,project.revision]);
 const row=plan?.models?.[model.model_uid],chain=row?.chain||[];
 const standalone=project.model_import?.package_mode==='standalone';
 return <div className="registration-tree">
  <section><h4>{t('登记与来源')} <small>{model.registration_record?.国家}</small></h4>
   {!plan&&<small><LoadingRing/> {t('正在读取宿主登记…')}</small>}
   <ul>{row?.sources.map((r:Row,i:number)=><Group key={i} label={<FileLink file={r.tech||r.source} label={[r.y,r.h].filter(Boolean).join(' · ')}/>}>
    {r.tech&&<Entry type="引用" file={r.tech}>enable_equipments = {'{ '+r.h+' }'}</Entry>}
    {r.base&&<Entry type="引用" file={r.base}>{t('母型定义')}</Entry>}
    {r.family&&<Entry type="引用" file={r.family}>{r.role}</Entry>}
    {r.source&&<Entry type="引用" file={r.source}>{t('原始登记')}</Entry>}
   </Group>)}
   {chain.length>0&&<Group label={t('模型实体与网格')}>{chain.map((d:Row)=><Group key={d.name} label={d.name}>
     <Entry type="引用" file={d}>name = "{d.name}"{d.clone&&<><br/>clone = "{d.clone}"</>}</Entry>
     {d.mesh&&<Entry type="引用" file={d.definition}>pdxmesh = "{d.mesh}"</Entry>}
     {d.physical&&<Entry type="引用" file={d.physical}>{t('模型文件')}</Entry>}
   </Group>)}</Group>}
   {row?.icon&&<Entry type="引用" file={row.icon}>{t('原始图标')}</Entry>}</ul>
   {row?.issue&&<small>{localizeMessage(row.issue)}</small>}{children}
  </section>
  <section><h4>{t('预计引用与导入链路')} <small>{standalone?t('独立版 · 包内引用'):t('补丁版 · 外部引用')}</small></h4>
   <small>{t('按已保存项目预估 · 文件及行号以生成结果为准')}</small>
   {!plan?<div role="status"><LoadingRing/> {t('正在计算导出链路…')}</div>:plan.error?<div role="alert">{localizeMessage(plan.error)}</div>:
    <ul>{row?.targets.map((r:Row)=><Target key={r.aliasname} r={r} plan={plan} chain={chain}/>)}
     {row?.pool&&<Entry type="引用" file={row.pool}>models = {'{ '+chain[0]?.name+' }'}</Entry>}
     {!row?.targets.length&&!row?.pool&&<li>{t('无预计登记')}</li>}</ul>}
   {plan&&<button type="button" onClick={()=>setRetry(x=>x+1)}>{t('重新核对')}</button>}
  </section>
 </div>
}
