import {useState} from 'react';
import {t} from './i18n';
import type {State,Row} from './api';

function Description({item}:{item:Row}){
 return <div style={{overflowWrap:'anywhere'}}>
   <code>{item.entity}</code> · {item.country||'—'} · {item.owners?t('原始挂接主体')+' × '+item.owners:t('暂无挂接')}
   {item.standalone&&' · '+t('另有独立入口')}
   {item.status!=='resolved'&&<strong> · {t('资源不完整')}</strong>}
   <div><small>{item.path||item.mesh||item.source?.file} {item.issues?.join(' / ')}</small></div>
 </div>;
}

export function ComponentLibrary({state}:{state:State}){
 const [query,setQuery]=useState('');
 const [open,toggle]=useState(false);
 const nodes:Row[]=state.sources.flatMap(s=>s.components||[]);
 if(!nodes.length)return null;
 return <details onToggle={e=>toggle(e.currentTarget.open)}>
  <summary>{t('附属组件库')} · {nodes.length}</summary>
  {open&&<div style={{maxHeight:240,overflow:'auto',maxWidth:'min(480px,60vw)'}}>
   <input aria-label={t('搜索组件')} placeholder={t('搜索组件')} value={query} onChange={e=>setQuery(e.target.value)}/>
   <div>{t('暂无挂接')} · {nodes.filter(n=>!n.owners).length}</div>
   {nodes.filter(n=>[n.entity,n.country,n.path].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
     .map((item,i)=><Description key={i} item={item}/>)}
  </div>}
 </details>;
}

export function Assembly({state,row}:{state:State;row:Row}){
 const links:Row[]=row.source_inventory?.attachments||[];
 const nodes:Row[]=state.sources.find(s=>s.source_uid===row.source_uid)?.components||[];
 if(!nodes.length||!links.length)return null;
 const byName=new Map(nodes.map(n=>[n.entity,n]));
 function branch(list:Row[],seen:Set<string>){
  const groups=new Map<string,Row[]>();
  for(const edge of list){
   const group=byName.get(edge.target)?.group;
   const id=group?'pose:'+group:'entity:'+edge.target;
   if(!groups.has(id))groups.set(id,[]);
   groups.get(id)!.push(edge);
  }
  return [...groups].map(([id,edges])=>{
   const first=byName.get(edges[0].target);
   return <details key={id} style={{marginLeft:8,overflowWrap:'anywhere'}}>
    <summary>{first?.mesh||edges[0].target} · {edges.length} {first?.owners>1&&t('共享组件')}</summary>
    {edges.map((edge,i)=>{
     const item=byName.get(edge.target);
     return <div key={i}>
       <small>{edge.slot} · {edge.node}</small>
       {item?<Description item={item}/>:<code>{edge.target}</code>}
       {!!item?.links?.length&&!seen.has(edge.target)&&branch(item.links,new Set([...seen,edge.target]))}
     </div>;
    })}
   </details>;
  });
 }
 return <details><summary>{t('原始挂接组合')} · {links.length}</summary>
   {branch(links,new Set([row.source_entity]))}
 </details>;
}
