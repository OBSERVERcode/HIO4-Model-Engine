import {useMemo,useState} from 'react';
import {Button,Dialog,DialogBody,DialogContent,DialogSurface,DialogTitle,Input} from '@fluentui/react-components';
import {t} from './i18n';
import type {Row,State} from './api';

type Props={catalog:Row;state:State;locate:(id:string)=>void};

function Results({catalog,state,locate}:Props){
 const index=catalog.physical_index, summary=catalog.physical_summary;
 const [query,search]=useState(''),[mode,filter]=useState('source');
 const [selected,select]=useState(''),[limit,more]=useState(60);
 const origins=useMemo(()=>{
  const byEntity=new Map<string,Row>();
  for(const m of state.models){
   const inv=m.source_inventory;
   if(inv)for(const item of [inv,...(inv.aliases||[])])
    byEntity.set(item.entity,{item,leader:m.source_entity,id:m.deleted?null:m.model_uid,visual:inv.physical_id});
  }
  for(const row of catalog.excluded_appearances||[]){
   for(const item of [row,...(row.aliases||[])])
    byEntity.set(item.entity,{item,leader:row.entity,excluded:row.appearance_origin,reference:row.official_reference});
  }
  return byEntity;
 },[state.models,catalog.excluded_appearances]);
 const files=useMemo(()=>Object.entries(index.files) as [string,Row][],[index]);
 const matches=useMemo(()=>{
  const q=query.trim().toLowerCase().replaceAll('\\','/');
  return files.filter(([key,f])=>{
   if(mode==='source'&&f.layer!==index.layers.length-1)return false;
   if(mode==='excluded'&&!f.entities?.some((name:string)=>origins.get(name)?.excluded))return false;
   if(mode==='unlinked'&&!f.unlinked)return false;
   if(mode==='overrides'&&!f.overrides)return false;
   if(mode==='copies'&&!index.copies[f.sha256])return false;
   return !q||key.includes(q)||f.sha256?.includes(q)||f.overrides?.some((o:Row)=>o.sha256?.includes(q))
    ||f.declarations?.some((d:Row)=>d.name.toLowerCase().includes(q)||d.file.toLowerCase().includes(q))
    ||f.entities?.some((name:string)=>name.toLowerCase().includes(q))
    ||f.entity_candidates?.some((s:Row)=>s.name.toLowerCase().includes(q))
    ||f.references?.some((name:string)=>name.toLowerCase().includes(q));
  });
 },[files,query,mode,index,origins]);
 const key=selected||matches[0]?.[0],file=index.files[key];
 const names=useMemo(()=>{
  const linked=new Set<string>([...file?.entities||[],...file?.references||[]]);
  const parents=new Map<string,string[]>();
  for(const edge of index.dependency_edges){
   if(!parents.has(edge.target))parents.set(edge.target,[]);
   parents.get(edge.target)!.push(edge.source);
  }
  for(const name of linked)for(const parent of parents.get(name)||[])linked.add(parent);
  return Array.from(linked);
 },[file,index]);
 const layer=(record:Row)=>[index.layers[record.layer]?.name,index.layers[record.layer]?.author,record.package].filter(Boolean).join(' · ');
 const modes=[['source',t('来源文件')],...(catalog.excluded_appearances?.length?[['excluded',t('已排除')]]:[]),['unlinked',t('未关联网格')+' · '+summary.unlinked],['copies',t('同内容文件')],['overrides',t('覆盖记录')],['all',t('含依赖')]];
 return <>
  <div className="toolbar-row">
   <Input aria-label={t('查找文件、定义、实体或 SHA-256')} placeholder={t('查找文件、定义、实体或 SHA-256')} style={{minWidth:260,flex:1}}
    value={query} onChange={(_,d)=>{search(d.value);select('');more(60);}}/>
   {modes.map(([id,label])=><Button key={id} size="small" appearance={mode===id?'primary':'secondary'}
    onClick={()=>{filter(id);select('');more(60);}}>{label}</Button>)}
  </div>
  <div style={{display:'grid',gridTemplateColumns:'minmax(180px,34%) 1fr',gap:18,height:'56vh',marginTop:14,overflowWrap:'anywhere'}}>
   <div style={{overflow:'auto'}}>
    <small>{t('匹配文件')} · {matches.length}</small>
    {matches.slice(0,limit).map(([k,f])=><Button key={k} size="small" appearance={k===key?'primary':'subtle'}
     style={{display:'block',width:'100%',textAlign:'left',whiteSpace:'normal',overflowWrap:'anywhere'}} onClick={()=>select(k)}>{f.path}</Button>)}
    {matches.length>limit&&<Button onClick={()=>more(limit+60)}>{t('显示更多')}</Button>}
   </div>
   {file&&<div key={key} style={{overflow:'auto'}}>
    <strong>{file.path}</strong>
    <div>{file.masked?t('已被覆盖'):layer(file)}</div>
    <small>SHA-256 · {file.sha256||file.issue||'—'}</small>
    {file.ambiguous&&<div>{t('多个候选文件')}</div>}
    {file.unlinked&&<div>{file.unlinked==='declared'?t('已有定义，未关联实体'):t('未找到有效定义')}</div>}
    {file.mesh_reason==='conflict'&&<div>{t('声明有冲突，保留候选')}</div>}
    {file.mesh_reason==='shadowed'&&<div>{t('已被覆盖')}</div>}
    {file.linked_copies?.length>0&&<div>{t('存在已关联的相同网格，涂装需单独核对')}</div>}
    {file.entity_candidates?.map((s:Row,i:number)=><div key={i}><code>{s.name}</code> · {s.file} ({s.line})</div>)}
    {file.embedded?.issue&&<div>{file.embedded.issue}</div>}
    {file.embedded?.materials.map((m:Row,i:number)=><div key={i}><small>{m.slot?.join(' / ')} · {m.channel} · {m.file||m.issue||m.raw}</small></div>)}
    {file.overrides?.map((o:Row,i:number)=><div key={i}>{t('已被覆盖')} · {layer(o)} · {o.reason}<br/><small>{o.sha256||o.issue}</small></div>)}
    {index.copies[file.sha256]?.map((k:string)=>k!==key&&<div key={k}>{t('同内容文件')} · {index.files[k].path}</div>)}
    {file.declarations?.map((d:Row,i:number)=><div key={i}>{d.status} · <code>{d.kind} {d.name}</code> · {d.file} ({d.line}) · {layer(d)}
     {d.kind==='pdxmesh'&&d.status==='active'&&index.meshes[d.name]?.materials.map((m:Row,j:number)=>
      <div key={j}><small>{m.slot?.join(' / ')} · {m.channel} · {m.origin} · {m.file||m.issue}</small></div>)}</div>)}
    {!!file.candidates?.length&&<details><summary>{t('仅同名贴图线索')} · {file.candidates.length}</summary>{file.candidates.join(' / ')}</details>}
    <h4>{t('关联实体与原登记')} · {names.length}</h4>
    <Entities names={names} origins={origins} catalog={catalog} locate={locate}/>
   </div>}
  </div>
 </>;
}

function Entities({names,origins,catalog,locate}:{names:string[];origins:Map<string,Row>;catalog:Row;locate:Props['locate']}){
 const [limit,more]=useState(40),[active,expand]=useState('');
 return <>{names.slice(0,limit).map(name=>{
  const owner=origins.get(name),extra=catalog.physical_index.references[name],item=owner?.item;
  return <div key={name}>
   <Button appearance="subtle" size="small" aria-expanded={name===active} onClick={()=>expand(name===active?'':name)}>
    {name===active?'▾':'▸'} {name}{owner&&name!==owner.leader?' → '+owner.leader:''}</Button>
   {name===active&&<div className="card">
    {owner?.excluded&&<div>{t('已排除')} · {owner.excluded==='official'?t('官方已有外观'):owner.excluded==='official_mesh'?t('含官方网格'):t('待核对外观')} {owner.reference}</div>}
    {owner?.id&&<Button size="small" onClick={()=>locate(owner.id)}>{t('编辑单位')}</Button>}
    {item?.source&&<div>{item.source.file} ({item.source.line}) · {item.pdxmesh}</div>}
    {item?.direct_mesh_site&&<div>{t('仅确认网格引用，实体链仍有阻断')} · {item.direct_mesh_site.pdxmesh}</div>}
    {item?.issues?.map((issue:string,i:number)=><div key={i}>{issue}</div>)}
    {catalog.physical_index.repairs?.filter((r:Row)=>[name,item?.pdxmesh,extra?.pdxmesh].includes(r.requested)).map((r:Row,i:number)=>
     <div key={i}>{t('资源复核依据')} · {r.kind} · {r.requested} → {r.declared} · {r.file} {r.line}</div>)}
    {item?.inherited_visual&&<div>{t('沿依赖定义找到')}</div>}
    {extra&&<div>{t('补充证据，不改变原登记')} · {extra.source.file} ({extra.source.line}) · {extra.pdxmesh}</div>}
    {[...catalog.edges,...catalog.physical_index.dependency_edges].filter((e:Row)=>e.source===name||e.target===name).map((e:Row,i:number)=>
     <div key={i}>{e.source} → {e.target} · {e.kind} {e.slot} {e.node} · {e.file} ({e.line})</div>)}
    {(item?.memberships||[]).map((m:Row,i:number)=><details key={i}><summary>{m.kind||'graphic_db.models'} · {m.country} {m.equipment} {m.technology} · {m.file} ({m.line})</summary>
     <pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify(m,null,2)}</pre></details>)}
    {extra?.memberships.map((m:Row,i:number)=><details key={'dep'+i}><summary>{t('补充证据')} · {m.kind||'graphic_db.models'} · {m.country} {m.equipment} {m.technology} · {m.file} ({m.line})</summary>
     <pre style={{whiteSpace:'pre-wrap'}}>{JSON.stringify(m,null,2)}</pre></details>)}
    {catalog.physical_index.shared[owner?.visual]&&<div>{t('相同外观的独立记录')} · {catalog.physical_index.shared[owner!.visual].join(' / ')}</div>}
   </div>}
  </div>;
 })}{names.length>limit&&<Button onClick={()=>more(limit+40)}>{t('显示更多')}</Button>}</>;
}

export default function PhysicalLookup(props:Props){
 const [open,toggle]=useState(false);
 if(props.catalog.physical_stale)return <small>{t('依赖已复查，重新扫描后可反查文件')}</small>;
 if(!props.catalog.physical_index)return null;
 return <>
  <Button size="small" onClick={()=>toggle(true)}>{t('文件反查')} · {props.catalog.physical_summary.source_meshes}</Button>
  <Dialog open={open} onOpenChange={(_,data)=>toggle(data.open)}>
   <DialogSurface style={{maxWidth:'min(1140px,94vw)'}}><DialogBody>
    <DialogTitle action={<Button onClick={()=>toggle(false)}>{t('关闭')}</Button>}>{t('文件反查')}</DialogTitle>
    <DialogContent>{open&&<Results {...props} locate={id=>{toggle(false);props.locate(id);}}/>}</DialogContent>
   </DialogBody></DialogSurface>
  </Dialog>
 </>;
}
