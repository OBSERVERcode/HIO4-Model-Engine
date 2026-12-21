import {t as uiText} from './i18n';
import {useState} from 'react';
import {Button} from '@fluentui/react-components';
import type {Row,State} from './api';
import SpecialProjectMark,{projectSearch} from './SpecialProjectMark';
import {useUiLanguage} from './i18n';
import './exportReview.css';

type Pin={tag:string;host:string;role:string;pin:string;options:string[]};
type Props={result:Row;locked:boolean;onOpen:(uid:string)=>void;
 onPin:(uid:string,choice:Pin,value:string)=>void};

export function setTier(state:State,uid:string,c:Pin,value:string):State{
 const found=state.deployments.filter(d=>d.model_uid===uid&&d.game_tag===c.tag&&!d.deleted&&d.enabled!==false);
 const target=found[0], byHost=target?.tech_choices||{};
 if(found.length!==1||(byHost[c.host]?.[c.role]||'')!==c.pin||
    (state.project.model_import?.host_kind||'vanilla')!==c.host||
    (value&&!c.options.includes(value)))throw Error('分配或档位已变化，请重新检查');
 const picks={...byHost[c.host]};
 if(value)picks[c.role]=value;
 else delete picks[c.role];
 const choices={...byHost};
 if(Object.keys(picks).length)choices[c.host]=picks;
 else delete choices[c.host];
 const next={...target,tech_choices:choices};
 if(!Object.keys(choices).length)delete next.tech_choices;
 return {...state,deployments:state.deployments.map(d=>d===target?next:d)};
}

function TierPicker({choice:c,locked,apply}:{choice:Pin;locked:boolean;apply:(value:string)=>void}){
 const en=useUiLanguage()==='en';
 const [value,setValue]=useState(c.pin);
 return <div className="export-tier">
   <label>{c.tag} · {c.role}
     <select data-check-tier value={value} disabled={locked} onChange={e=>setValue(e.target.value)}>
       <option value="">{en?'Inherit model or auto-match':'跟随源型号或自动匹配'}</option>
       {c.pin&&!c.options.includes(c.pin)&&<option value={c.pin} disabled>{en?'Invalid':'已失效'} · {c.pin}</option>}
       {c.options.map(id=><option key={id} value={id}>{id}</option>)}
     </select>
   </label>
   <Button data-apply-tier size="small" disabled={locked||value===c.pin} onClick={()=>apply(value)}>
    {value||!c.pin?(en?'Save and recheck':'保存并复查'):(en?'Clear and recheck':'清空并复查')}
   </Button>
 </div>;
}

export function ExportReview({result,locked,onOpen,onPin}:Props){
 const en=useUiLanguage()==='en';
 const rows:Row[]=result.entries;
 const [tab,setTab]=useState(result.unmapped_count?'skipped':'all');
 const [term,search]=useState('');
 const [page,setPage]=useState(0);
 const modes:Record<string,string>=en?
   {managed:'Linked',native:'Native pool',icons:'Icons only',models:'Models only',skipped:'Skipped'}:
   {managed:'插件联动',native:'原生池',icons:'仅图标',models:'仅模型',skipped:'未导出'};
 const labels:Record<string,string>={all:en?'All':'全部',skipped:modes.skipped,
   degraded:en?'Fallback':'降级',manual:en?'Country override':'手动选档',managed:modes.managed,
   native:en?'Native output':'原生输出'};
 const matches=(r:Row,k:string)=>k==='all'||(k==='degraded'?!!r.reason&&r.mode!=='skipped':
   k==='manual'?!!r.choice?.pin||r.choices?.some((p:Pin)=>p.pin):
   k==='native'?r.mode!=='managed'&&r.mode!=='skipped':r.mode===k);
 const q=term.trim().toLowerCase();
 const shown=rows.filter(r=>matches(r,tab)&&(!q||
  [r.number,r.name,r.origin,r.scope,r.equipment,r.role,r.technology,r.entity,r.icon,r.original_icon,r.name_key,r.reason,r.uid,projectSearch(r.projects)].join(' ').toLowerCase().includes(q)));
 const size=20;
 return <section className="export-review" data-review>
   <div className="export-tools">
     {Object.keys(labels).map(k=><Button key={k} size="small" data-review-filter={k}
       aria-pressed={tab===k} appearance={tab===k?'primary':'secondary'}
       onClick={()=>{setTab(k);setPage(0)}}>{labels[k]} · {rows.filter(r=>matches(r,k)).length}</Button>)}
     <input type="search" value={term} data-review-search aria-label={en?'Find assignment':'搜索分配'}
       placeholder={en?'Country, ID, model or equipment':'国家、编号、型号或装备'} onChange={e=>{search(e.target.value);setPage(0)}}/>
   </div>
   <small>{en?'Fallbacks are included in native output. Tier overrides affect the listed country only.':'降级项已计入原生输出。手动选档仅覆盖所列接收国，清空后恢复继承。'}</small>
   {shown.slice(page*size,(page+1)*size).map((r,i)=><article key={JSON.stringify([r.uid,r.scope,r.role,r.equipment,i,page])} data-review-row>
     <div>
       <strong>{[r.number,r.name].filter(Boolean).join(' · ')}<SpecialProjectMark records={r.projects}/></strong>
       <small>{r.origin} {r.technology||r.role}</small>
       {r.uid&&<Button size="small" appearance="subtle" data-open-source disabled={locked} onClick={()=>onOpen(r.uid)}>{en?'Edit source':'编辑源型号'}</Button>}
     </div>
     <div>
       {r.inherited_from&&<small>{r.inherit_kind==='early'?uiText("↑ 提前使用"):r.inherit_kind==='gap'?uiText("↓ 补空档"):uiText("↓ 保留旧款")} · {r.inherited_from}</small>}
       <b>{r.equipment||r.role||(en?'Unmapped':'待确认定位')}</b>
       <span>{r.scope}</span>
       {r.reason&&<span className="export-reason">{r.choices?.length===1&&r.reason.includes('年有多个档位')?
        (en?'Multiple tiers in the same year. Choose a technology / equipment pair below.':'同年有多个档位，请选择下方的科技 / 装备组合。'):r.reason}</span>}
       {(r.choices||(r.choice?[r.choice]:[])).map((c:Pin)=>
         <TierPicker key={c.tag+c.role} choice={c} locked={locked} apply={v=>onPin(r.uid,c,v)}/>)}
       {r.uid&&<details><summary>{en?'Entity, icon and weights':'实体、图标与权重'}</summary>
         <code>{r.entity}</code><code>{r.icon}</code>
         {r.projects?.map((p:Row)=><code key={p.project}>{[p.project,...(p.dlc||[])].join(' · ')}</code>)}
         {r.original_icon&&<code>{en?'Original icon':'原图标'} · {r.original_icon}</code>}
         {r.name_key&&<code>{en?'Name key':'名称键'} · {r.name_key}</code>}
         {r.weight&&<small>{en?'Weight':'权重'} {r.weight} {r.iconWeight&&' · '+(en?'Icon ':'图标 ')+r.iconWeight}</small>}
         {r.mode==='managed'&&<small>{en?'Model changes update ':'选模联动 · '}
          {r.design?.选模换图===false?(en?'keep icon':'保留图标'):(en?'icon':'换图')} · {r.design?.选模换名===false||r.design?.覆盖原版型号名===false?(en?'keep name':'保留名称'):(en?'name':'换名')}</small>}
       </details>}
     </div>
     <strong data-mode={r.mode}>{modes[r.mode]}</strong>
   </article>)}
   {!shown.length&&<p>{en?'No matching assignments':'没有符合条件的分配'}</p>}
   {shown.length>size&&<div className="export-tools">
     <Button size="small" disabled={!page} onClick={()=>setPage(page-1)}>{en?'Previous':'上一页'}</Button>
     <span>{page+1} / {Math.ceil(shown.length/size)} · {shown.length}</span>
     <Button size="small" disabled={(page+1)*size>=shown.length} onClick={()=>setPage(page+1)}>{en?'Next':'下一页'}</Button>
   </div>}
 </section>;
}
