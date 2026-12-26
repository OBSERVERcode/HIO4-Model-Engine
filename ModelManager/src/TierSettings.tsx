import LoadingRing from './LoadingRing';
import {t as uiText,useUiLanguage} from './i18n';
import {ExportSwitch,GroupSwitch} from './ExportSwitch';
import {useEffect,useState,useId} from 'react';
import {Button,Field,Input,Select} from '@fluentui/react-components';
import {type State,type Row,useProjectBridge} from './api';

export function TierSettings({state,options,set,disabled}:{state:State;options:Row;set:(v:Row)=>void;disabled:boolean}){
 const [tree,setTree]=useState<Record<string,Row[]>>({}),[err,fail]=useState('');
 const [query,search]=useState('');
 const [loading,setLoading]=useState(true);
 const bridge=useProjectBridge();
 const rules:Row[]=options.rules;
 useEffect(()=>{
   let live=true;setLoading(true);fail('');
   bridge<Record<string,Row[]>>('tier_tree',{revision:state.project.revision})
    .then(rows=>{if(live)setTree(rows)}).catch(e=>{if(live)fail(String(e))}).finally(()=>{if(live)setLoading(false)});
   return ()=>{live=false};
 },[state.project.revision]);
 const [focus,chooseRole]=useState('');
 const roles=Object.keys(tree).filter(k=>tree[k].length>1).sort();
 const label=(k:string)=>{const r=state.routes.find(r=>r.archetype===k);return [uiText(r?.name_zh||r?.name||""),k].filter(Boolean).join(' · ');};
 const eligible=roles.filter(k=>!tree[k][0].blocked);
 const selected=rules.filter(r=>r.tag==='*');
 const historyRules=rules.filter(r=>r.tag!=='*'&&(r.history||(!r.fill&&!r.start)))
  .map(r=>({...r,fill:false,start:'',fill_selected:false}));
 const fillRules=selected.filter(r=>r.fill||r.start||!r.history||r.fill_selected);
 const checked=new Set(fillRules.map(r=>r.role));

 const picked=eligible.filter(k=>checked.has(k)).length;
 function replace(next:Row[]){
  // Editing the last active route must not implicitly pause its parent after reload.
  set({...options,preferences:{...options.preferences,fill_enabled:true},rules:[...historyRules,...next]});
 }
 function withFill(keys:string[]){
  const existing=new Map(selected.map(r=>[r.role,r]));
  for(const role of keys){
   const prior=existing.get(role);
   existing.set(role,{start:'',history:0,...prior,role,tag:'*',fill:true});
  }
  return [...historyRules,...existing.values()];
 }
 function add(keys:string[]){
  set({...options,rules:withFill(keys)});
  if(keys.length)chooseRole(keys[0]);
 }
 function setEarlyAll(){
  // Preserve individual history/gap settings, without changing technology inheritance.
  const next=new Map(selected.map(r=>[r.role,r]));
  for(const role of eligible){
   const prior=next.get(role);
   next.set(role,{history:0,fill:true,...prior,tag:'*',role,start:tree[role][0].id});
  }
  replace([...next.values()]);
 }
 const routes=roles.filter(k=>label(k).toLowerCase().includes(query.trim().toLowerCase()));
 const group=useId();
 const en=useUiLanguage()==='en';
 const prefs=options.preferences||{};
 const settings=(delta:Row)=>set({...options,preferences:{...prefs,...delta}});
 const oldDepths=[...new Set<number>(rules.map(r=>r.history||0))];
 const hadHistory=rules.some(r=>r.history);
 const whole=oldDepths.length===1&&eligible.every(role=>rules.some(r=>r.role===role&&r.tag==='*'));
 const depth=prefs.history??(whole?oldDepths[0]:undefined);
 const historyOn=prefs.history_enabled??(!!prefs.history||hadHistory);
 const hasFill=selected.some(r=>r.fill||r.start);
 const legacyOnly=!fillRules.length&&rules.some(r=>r.tag!=='*'&&(r.fill||r.start));
 const fillOn=(prefs.fill_enabled??hasFill)&&!legacyOnly;
 const levels:[number,string][]=[[1,en?'1 tier':'最近一档'],[2,en?'2 tiers':'最近两档'],[3,en?'3 tiers':'最近三档'],[-1,en?'All lower tiers':'全部下级']];
 const setHistory=(on:boolean)=>settings({history_enabled:on,...(on&&!prefs.history&&!hadHistory?{history:1}:{})});
 const toggleFill=(on:boolean)=>{
  const next=on&&!hasFill&&!selected.some(r=>r.fill_selected)?withFill(eligible):[...historyRules,...selected];
  set({...options,rules:next,preferences:{...prefs,fill_enabled:on}});
 };
 function clearFill(keys:string[]){
  replace(selected.flatMap(r=>!keys.includes(r.role)?[r]:r.history?[{...r,start:'',fill:false,fill_selected:false}]:[]));
  chooseRole('');
 }
 const editable=eligible.filter(k=>routes.includes(k));
 const currentFill=fillRules.find(r=>r.role===focus)||fillRules[0];
 const steps=currentFill?tree[currentFill.role]||[]:[];
 const patchFill=(delta:Row)=>replace(selected.map(r=>r===currentFill?{...r,...delta,fill_selected:true}:r));
 return <>
 <section className="settings-block" data-history-settings>
  <header><ExportSwitch data-history-enabled label={en?'Technology inheritance':'科技继承'} checked={historyOn} disabled={disabled||!eligible.length} onChange={setHistory}/></header>
  <div className="setting-body">
   <small>{en?'Higher tiers keep their own models and include earlier ones from the same country and role.':'高档科技保留本档模型，并加入同国、同定位的低档型号。'}</small>
   <fieldset className="depth-options" disabled={disabled||!historyOn} aria-label={en?'Earlier tiers to include':'向高档继承范围'} data-history-depth>
    {levels.map(([n,text])=><label key={n}><input type="radio" name={group+'-inherit-depth'} data-depth={n}
     value={n} checked={depth===n} onChange={()=>settings({history:n,history_enabled:true})}/><span>{text}</span></label>)}
   </fieldset>
   {historyOn&&!levels.some(([n])=>depth===n)&&<small role="status">{en?'Existing rules are active. Choose a range to apply it to all eligible routes.':'正在沿用旧项目的分项规则。选择范围后统一应用到所有可继承路线。'}</small>}
   <small>{en?'Counts only tiers with models. Empty tiers are handled separately.':'只计算有模型的科技档。空档由下方的缺失补充处理。'}</small>
   {loading&&<LoadingRing/>}
   {err&&<small role="alert">{err}</small>}
  </div>
 </section>
 <section className="settings-block" data-tier-settings>
  <header><ExportSwitch data-fill-enabled label={en?'Fill missing models':'模型缺失补充'} checked={fillOn} disabled={disabled||(!eligible.length&&!hasFill)} onChange={toggleFill}/></header>
  <div className="setting-body">
   <small>{en?'One switch for all countries. Each country fills gaps from its own lower tiers. Shared models stay at their assigned tiers.':'所有国家共用此开关。各国只用本国同路线最近的低档型号补空档。外国共享型号保留原分配，不参与补缺。'}</small>
   {legacyOnly&&<small role="status">{en?'Old country-only gap rules are inactive. Turn on to use common rules.':'旧版单国补充规则已停用。开启后统一应用到所有国家。'}</small>}
   <details className="fill-details">
    <summary>{en?'Advanced gap settings':'高级补充设置'} <small>{picked} / {eligible.length}</small></summary>
    <fieldset className="tier-route-panel" disabled={disabled||!fillOn}>
     <small>{en?'Route settings apply to every country. Excludes special projects and parallel branches.':'路线设置对所有国家生效。特殊项目与平行分支不自动补充。'}</small>
     <GroupSwitch data-tier-all label={en?'All eligible routes':'全部可补充路线'} values={eligible.map(k=>checked.has(k))}
      onChange={on=>on?add(eligible):clearFill(eligible)}/>
     <GroupSwitch data-tier-fill-all label={en?'Fill gaps on selected routes':'补齐已选路线的空档'} values={fillRules.map(r=>!!r.fill)}
      onChange={on=>replace(selected.map(r=>fillRules.includes(r)?{...r,fill:on,fill_selected:true}:r))}/>
     <GroupSwitch data-tier-early-all label={en?'Extend back to earliest tier':'全部向前补至最早档'}
      values={eligible.map(k=>selected.some(r=>r.role===k&&r.start===tree[k][0].id))}
      onChange={on=>on?setEarlyAll():replace(selected.map(r=>({...r,start:'',fill_selected:r.fill_selected||!!r.start})))}/>
     <small>{en?'Use the first available model for earlier empty tiers.':'早期空档使用本路线最早已有的型号。'}</small>
     <Input type="search" value={query} placeholder={uiText("搜索名称或装备 ID")} aria-label={uiText("搜索科技路线")} onChange={(_,d)=>search(d.value)}/>
     {!!query&&<GroupSwitch label={en?'Search results':'当前搜索结果'} values={editable.map(k=>checked.has(k))} onChange={on=>on?add(editable):clearFill(editable)}/>}
     <div className="export-scroll" tabIndex={0} role="region" aria-label={uiText("科技路线")}>
      {routes.map(k=><ExportSwitch key={k} data-tier-role={k} label={uiText(state.routes.find(r=>r.archetype===k)?.name||k)}
       hint={tree[k][0].blocked?uiText(tree[k][0].blocked):undefined} checked={checked.has(k)}
       disabled={!!tree[k][0].blocked&&!checked.has(k)} onChange={on=>on?add([k]):clearFill([k])}/>)}
      {!routes.length&&<small>{uiText("没有匹配的路线")}</small>}
     </div>
     {!!fillRules.length&&<Button size="small" data-tier-clear onClick={()=>clearFill(selected.map(r=>r.role))}>{en?'Clear all gap settings':'清空补充设置'}</Button>}
     {currentFill&&<>
      <Field label={uiText("单条路线设置")}><Select data-tier-detail value={currentFill.role} onChange={e=>chooseRole(e.target.value)}>
       {fillRules.map(r=><option value={r.role} key={r.role}>{label(r.role)}</option>)}
      </Select></Field>
      <ExportSwitch label={uiText("这条路线缺少模型时继承最近下级")} checked={!!currentFill.fill} onChange={fill=>patchFill({fill})}/>
      <Field label={uiText("首个已有模型向早期补充至")}><Select data-tier-start value={currentFill.start||''} onChange={e=>patchFill({start:e.target.value})}>
       <option value="">{uiText("不提前使用")}</option>{steps.map(t=><option key={t.id} value={t.id}>{t.year} · {t.equipment}</option>)}
      </Select></Field>
      <Button size="small" onClick={()=>clearFill([currentFill.role])}>{uiText("取消此路线补充")}</Button>
     </>}
    </fieldset>
   </details>
  </div>
 </section>
 </>;
}
