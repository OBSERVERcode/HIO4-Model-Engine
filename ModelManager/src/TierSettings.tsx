import {t as uiText} from './i18n';
import {useEffect,useState} from 'react';
import {Button,Checkbox,Field,Input,Select} from '@fluentui/react-components';
import {type State,type Row,useProjectBridge} from './api';

export function TierSettings({state,options,set,disabled}:{state:State;options:Row;set:(v:Row)=>void;disabled:boolean}){
 const [tree,setTree]=useState<Record<string,Row[]>>({}),[err,fail]=useState('');
 const [query,search]=useState('');
 const bridge=useProjectBridge();
 const rules:Row[]=options.rules;
 const shared=state.models.flatMap(m=>(m.deleted?[]:m.cross_rules||[]).flatMap((r:Row)=>{
  if(r.enabled===false||r.scope!=='countries')return [];
  const split=(v='')=>v.split(/[\s,，、]+/).filter(Boolean);
  const excluded=new Set(split(r.exclude));
  return [...split(r.countries),...split(r.groups).flatMap(g=>state.project.country_groups?.[g]?.tags||[])]
   .filter(t=>!excluded.has(t));
 }));
 const tags=[...new Set([...state.deployments.filter(d=>!d.deleted).map(d=>d.game_tag),...shared])]
  .filter(t=>t&&t!=='GEN').sort();
 useEffect(()=>{
   let live=true;
   bridge<Record<string,Row[]>>('tier_tree',{revision:state.project.revision})
    .then(rows=>{if(live)setTree(rows)}).catch(e=>{if(live)fail(String(e))});
   return ()=>{live=false};
 },[state.project.revision]);
 const [tag,chooseTag]=useState('*');
 const [focus,chooseRole]=useState('');
 const roles=Object.keys(tree).filter(k=>tree[k].length>1).sort();
 const label=(k:string)=>{const r=state.routes.find(r=>r.archetype===k);return [uiText(r?.name_zh||r?.name||""),k].filter(Boolean).join(' · ');};
 const eligible=roles.filter(k=>!tree[k][0].blocked);
 const selected=rules.filter(r=>r.tag===tag);
 const fillRules=selected.filter(r=>r.fill||r.start||!r.history);
 const checked=new Set(fillRules.map(r=>r.role));
 const current=selected.find(r=>r.role===focus)||selected[0];
 const allTags=[...new Set(['*',...tags,...rules.map(r=>r.tag)])];
 const picked=eligible.filter(k=>checked.has(k)).length;
 function replace(next:Row[]){set({...options,rules:[...rules.filter(r=>r.tag!==tag),...next]})}
 function add(keys:string[]){
  const next=keys.filter(k=>!checked.has(k)).map(role=>({start:'',history:0,...(selected.find(r=>r.role===role)??rules.find(r=>r.tag==='*'&&r.role===role)),role,tag,fill:true}));
  replace([...selected.filter(r=>!next.some(n=>n.role===r.role)),...next]);
  if(next.length)chooseRole(next[0].role);
 }
 const early=selected.filter(r=>eligible.includes(r.role)&&r.start===tree[r.role][0].id).length;
 function setEarlyAll(){
  // Preserve individual history/gap settings, including inherited country defaults.
  const next=new Map(selected.map(r=>[r.role,r]));
  for(const role of eligible){
   const prior=next.get(role)??rules.find(r=>r.tag==='*'&&r.role===role);
   next.set(role,{history:0,fill:true,...prior,tag,role,start:tree[role][0].id});
  }
  replace([...next.values()]);
 }
 function patch(fields:Row){replace(selected.map(r=>r===current?{...r,...fields}:r))}
 const tiers=current?tree[current.role]||[]:[];
 const fillAll=selected.length>0&&selected.every(r=>r.fill);
 const routes=roles.filter(k=>label(k).toLowerCase().includes(query.trim().toLowerCase()));
  const [depth,chooseDepth]=useState(1);
 const [historyQuery,searchHistory]=useState('');
 const historyRoutes=roles.filter(k=>label(k).toLowerCase().includes(historyQuery.trim().toLowerCase()));
 const historyCount=selected.filter(r=>eligible.includes(r.role)&&r.history).length;
 function setHistory(keys:string[],history:number){
  const next=new Map(selected.map(r=>[r.role,r]));
  for(const role of keys){
   const prior=next.get(role)??rules.find(r=>r.tag==='*'&&r.role===role);
   next.set(role,{fill:false,start:'',...prior,tag,role,history});
  }
  replace([...next.values()].filter(r=>tag!=='*'||r.fill||r.start||r.history||!keys.includes(r.role)));
 }
 function clearFill(keys:string[]){
  replace(selected.flatMap(r=>!keys.includes(r.role)?[r]:r.history?[{...r,start:'',fill:false}]:[]));
  chooseRole('');
 }
 const countrySelect=(history=false)=><Field label={uiText("接收国家（两框同步）")}>
  <Select data-tier-country={history?undefined:true} data-history-country={history?true:undefined}
    value={tag} onChange={e=>{chooseTag(e.target.value);chooseRole('')}}>
   {allTags.map(t=><option value={t} key={t}>{t==='*'?uiText("全部接收国"):t}</option>)}
  </Select>
 </Field>;
 function levels(full:boolean){
  return <>{full&&<option value="0">{uiText("不继承")}</option>}<option value="1">{uiText("最近一档")}</option><option value="2">{uiText("最近两档")}</option><option value="3">{uiText("最近三档")}</option><option value="-1">{uiText("全部下级型号")}</option></>;
 }
 return <><section className="export-panel" data-tier-settings>
  <header><strong>{uiText("模型缺失补充")}</strong><small>{picked} / {eligible.length} {uiText("条路线")}</small></header>
  <div className="export-scroll" tabIndex={0} aria-label={uiText("模型缺失补充")} role="region">
  <fieldset disabled={disabled} className="tier-route-panel">
   <small>{uiText("“整个项目”按接收国和定位补空档，支持指定装备、国家和国家组。单国设置优先。特殊项目、大洲、全球和阵营规则不扩展。")}</small>
   {err&&<small role="alert">{err}</small>}
   {countrySelect()}
   <div className="export-tools">
    <strong>{uiText("科技路线 · 已选")} {picked} / {eligible.length}</strong>
    <Button data-tier-all size="small" disabled={picked===eligible.length} onClick={()=>add(eligible)}>{uiText("全选可继承路线")}</Button>
    <Button data-tier-clear size="small" disabled={!selected.length} onClick={()=>clearFill(selected.map(r=>r.role))}>{uiText("清空本组补充")}</Button>
   </div>
   <label className="tier-fill"><input data-tier-fill-all type="checkbox" checked={fillAll} disabled={!selected.length||disabled}
    ref={el=>{if(el)el.indeterminate=!fillAll&&selected.some(r=>r.fill)}}
    onChange={()=>replace(selected.map(r=>({...r,fill:!fillAll})))}/> {uiText("无模型时默认继承最近有模型的下级科技")}</label>
   <div className="mod-note">
    <div className="export-tools">
     <strong>{uiText("早期补充")}</strong>
     <Button size="small" data-tier-early-all disabled={early===eligible.length} onClick={setEarlyAll}>{uiText("全部类型补至最早档")}</Button>
     <Button size="small" data-tier-early-clear disabled={!selected.some(r=>r.start)}
      onClick={()=>replace(selected.map(r=>({...r,start:''})))}>{uiText("取消本组早期补充")}</Button>
    </div>
    <small>{uiText("自动勾选本组全部可继承路线，用各自首个已有模型补齐更早的空档。已有模型不变。已有的科技继承设置保持不变。")}</small>
    {!!early&&<small data-tier-early-count role="status">{uiText("已设为补至最早档 ·")} {early} / {eligible.length} {uiText("条路线")}</small>}
   </div>
   <details open className="tier-choices">
    <summary>{uiText("勾选科技路线")}</summary>
    <Input type="search" value={query} placeholder={uiText("搜索名称或装备 ID")} aria-label={uiText("搜索科技路线")} onChange={(_,d)=>search(d.value)}/>
    {!err&&!Object.keys(tree).length&&<small>{uiText("正在读取科技路线…")}</small>}
    {!!roles.length&&!routes.length&&<small>{uiText("没有匹配的路线")}</small>}
   <div className="tier-route-grid" role="group" aria-label={uiText("科技路线")}>
    {routes.map(k=><label key={k} title={uiText(tree[k][0].blocked||"")||label(k)}>
     <input type="checkbox" data-tier-role={k} checked={checked.has(k)} disabled={disabled||!!tree[k][0].blocked&&!checked.has(k)}
      onChange={e=>e.target.checked?add([k]):clearFill([k])}/>
     <span>{label(k)}{tree[k][0].blocked?uiText("（需逐档指定）"):''}</span>
    </label>)}
   </div>
   <small>{uiText("同年多档、重复装备或平行分支需逐档指定。清空只移除当前接收组的规则。")}</small>
   </details>
   {current&&<div className="card asset-fields">
    <Field label={uiText("单条路线设置")}><Select data-tier-detail value={current.role} onChange={e=>chooseRole(e.target.value)}>
     {selected.map(r=><option value={r.role} key={r.role}>{label(r.role)}</option>)}
    </Select></Field>
    {(!tiers.length||tiers[0].blocked)&&<small role="alert">{uiText(tiers[0]?.blocked||"")||uiText("路线已失效，请移除此规则")}</small>}
    <Checkbox label={uiText("这条路线缺少模型时继承最近下级")} checked={!!current.fill} onChange={(_,v)=>patch({fill:!!v.checked})}/>
    <div className="scene-pair">
     <Field label={uiText("首个已有模型向早期补充至")}><Select data-tier-start value={current.start||''} onChange={e=>patch({start:e.target.value})}>
      <option value="">{uiText("不提前使用")}</option>{tiers.map(t=><option key={t.id} value={t.id}>{t.year} · {t.equipment}</option>)}
     </Select></Field>
    </div>
    <Button size="small" onClick={()=>clearFill([current.role])}>{uiText("取消此路线补充")}</Button>
   </div>}
   <small>{uiText("保存后点“检查导出”，核对继承来源。原始服役年、库存和解锁条件保持不变。")}</small>
   <Field label={uiText("模型显示名称格式")} hint={uiText("支持 year、country、name、author。方括号保留括号，花括号只填内容。")}>
    <Input value={options.format} onChange={(_,v)=>set({...options,format:v.value})}/>
   </Field>
   <Checkbox label={uiText("项目导出时将格式应用到未手填的联动卡名称")} checked={options.formatCards} onChange={(_,v)=>set({...options,formatCards:!!v.checked})}/>
   <small>{uiText("例如 [country] [year]")} {'{name}'}{uiText("。手填名称和本地化键优先，源型号、技术键与服役年份保持不变。")}</small>
  </fieldset>
  </div>
 </section>
 <section className="export-panel" data-history-settings>
  <header><strong>{uiText("科技继承")}</strong><small>{uiText("已开启")} {historyCount} / {eligible.length}</small></header>
  <div className="export-scroll" tabIndex={0} aria-label={uiText("科技继承")} role="region">
   <fieldset disabled={disabled} className="tier-route-panel">
    <small>{uiText("上位科技保留本档模型，并加入同国、同定位的下级型号。本档优先，按有模型的科技档计数。空档由“模型缺失补充”控制。")}</small>
    {countrySelect(true)}
    <Field label={uiText("批量继承范围")}><Select data-history-depth value={String(depth)} onChange={e=>chooseDepth(Number(e.target.value))}>
     {levels(false)}
    </Select></Field>
    <div className="export-tools">
     <Button size="small" data-history-all disabled={!eligible.length} onClick={()=>setHistory(eligible,depth)}>{uiText("全部路线应用")}</Button>
     <Button size="small" data-history-none disabled={!eligible.length} onClick={()=>setHistory(eligible,0)}>{uiText("全部关闭继承")}</Button>
    </div>
    <Input type="search" value={historyQuery} placeholder={uiText("搜索科技路线")} aria-label={uiText("搜索继承路线")} onChange={(_,d)=>searchHistory(d.value)}/>
    {historyRoutes.map(role=>{
     const own=selected.find(r=>r.role===role);
     const rule=own??rules.find(r=>r.tag==='*'&&r.role===role);
     return <div className="history-route" key={role}>
      <label htmlFor={'history-'+role}>{label(role)}{!own&&rule?uiText("（沿用全部接收国）"):''}</label>
      <Select id={'history-'+role} data-history-role={role} disabled={!!tree[role][0].blocked} title={uiText(tree[role][0].blocked||"")||label(role)}
       value={String(rule?.history??0)} onChange={e=>setHistory([role],Number(e.target.value))}>
       {levels(true)}
      </Select>
     </div>
    })}
    {err&&<small role="alert">{err}</small>}
    <small>{uiText("保存后可在检查导出中核对来源。继承的模型也参与过滤，不改变原科技解锁条件。")}</small>
   </fieldset>
  </div>
 </section></>;
}
