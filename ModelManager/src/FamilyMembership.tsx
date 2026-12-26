import LevelLabel from './LevelLabel';
import {useMemo,useState} from 'react';
import {Button,Dialog,DialogActions,DialogBody,DialogContent,DialogSurface,DialogTitle,Field,Input,Combobox,Option} from '@fluentui/react-components';
import {Add20Regular} from '@fluentui/react-icons';
import {uid,type Row,type State} from './api';
import {localizeMessage,uiName,useUiLanguage} from './i18n';
import {selectPositioning} from './SearchSelect';

const series=(f:Row)=>f.series_name?.trim()||f.name_en||f.name_zh||'—';
const label=(f:Row)=>f.series_family_label?.trim()||uiName(f)||'—';
const path=(f:Row)=>'IV · '+series(f)+'  /  V · '+label(f);
const key=(v:string)=>v.toUpperCase().replace(/[\s‐‑‒–—−-]/g,'');
function scope(f:Row,m?:Row){
 const role=m?.reality_role||f.reality_role;
 return f.country_uid+'|'+(role?'role:'+role:'route:'+(m?.route_uid||f.route_uid||''));
}
function useFamilies(state:State){
 return useMemo(()=>{
  const bases=new Map(state.models.filter(m=>m.is_base&&!m.deleted).map(m=>[m.family_uid,m]));
  const families=new Map(state.families.filter(f=>!f.deleted).map(f=>[f.family_uid,f]));
  return {bases,families,peers:(f:Row,m?:Row)=>[...families.values()].filter(other=>
   scope(other,bases.get(other.family_uid))===scope(f,m)).sort((a,b)=>path(a).localeCompare(path(b),undefined,{numeric:true}))};
 },[state]);
}
type Edit={state:State;row:Row;change:(patch:Row)=>void};

function NameList({value,options,change,placeholder,seriesField=false,disabled}:{
 value:string;options:string[];change:(v:string)=>void;placeholder:string;seriesField?:boolean;disabled?:boolean
}){
 const en=useUiLanguage()==='en';
 const [filter,setFilter]=useState('');
 const [draft,setDraft]=useState<string>();
 const choices=[...new Set(options.filter(Boolean))].filter(v=>key(v).includes(key(filter)));
 const title=seriesField?(en?'New series':'新增系列'):(en?'New family':'新增家族');
 const duplicate=options.some(v=>key(v)===key(draft||''));
 const valid=!!key(draft||'')&&!duplicate;
 function submit(){
  if(!valid)return;
  change(draft!.trim());setDraft(undefined);setFilter('');
 }
 return <div className="family-name-row">
  <Combobox freeform disabled={disabled} positioning={selectPositioning} placeholder={placeholder}
   input={{[seriesField?'data-base-series':'data-family-label']:true}}
   value={value} selectedOptions={value?[value]:[]}
   onChange={e=>{setFilter(e.target.value);change(e.target.value)}}
   onOpenChange={(_,d)=>{if(!d.open)setFilter('')}}
   onOptionSelect={(_,d)=>{if(d.optionValue)change(d.optionValue)}}>
   {choices.map(v=><Option key={v} value={v}>{v}</Option>)}
  </Combobox>
  <Button disabled={disabled} icon={<Add20Regular/>} title={title} aria-label={title}
    data-new-level={seriesField?'IV':'V'} onClick={()=>setDraft('')}/>
  {draft!==undefined&&<Dialog open onOpenChange={(_,d)=>{if(!d.open)setDraft(undefined)}}>
   <DialogSurface className="dialog-compact" data-new-family-path><DialogBody>
    <DialogTitle>{title}</DialogTitle>
    <DialogContent>
     <Field label={seriesField?(en?'Series name':'系列名称'):(en?'Family name':'家族显示名称')}
       validationMessage={duplicate?(en?'Already exists. Select it from the list.':'名称已存在，请从下拉列表选择。'):undefined}>
      <Input value={draft} onChange={(_,d)=>setDraft(d.value)}
       onKeyDown={e=>{if(e.key==='Enter'&&!e.nativeEvent.isComposing){e.preventDefault();submit()}}}/>
     </Field>
    </DialogContent>
    <DialogActions><Button onClick={()=>setDraft(undefined)}>{en?'Cancel':'取消'}</Button>
     <Button data-confirm-path appearance="primary" disabled={!valid} onClick={submit}>{en?'Add':'新增'}</Button>
    </DialogActions>
   </DialogBody></DialogSurface>
  </Dialog>}
 </div>;
}

export function FamilyNames({state,row,change}:Edit){
 const en=useUiLanguage()==='en';
 const {families,peers}=useFamilies(state);
 const current=families.get(row.family_uid);
 const options=peers(current||row,row);
 // A variant can carry the names of a previous parent. Start from the live family.
 const title=current?row._familyPath?.series??series(current):row.series_name??'';
 const name=current?row._familyPath?.label??label(current):row.series_family_label??'';
 const familyOptions=(iv:string)=>options.filter(f=>key(series(f))===key(iv||row.name_en||row.name_zh||''));
 const names=familyOptions(title);
 const multiple=current&&state.models.some(m=>m.family_uid===row.family_uid&&!m.deleted&&m.model_uid!==row.model_uid);
 const match=names.some(f=>f!==current&&key(label(f))===key(name||uiName(row)||''));
 function select(iv:string,v:string){
  if(!current){change({series_name:iv,manual_series:!!iv.trim(),series_family_label:v});return}
  const same=key(iv)===key(series(current))&&key(v)===key(label(current));
  const dest=same?current:familyOptions(iv).find(f=>key(label(f))===key(v));
  const target=dest&&dest!==current?dest.family_uid:undefined;
  const split=multiple&&!dest?(row._splitFamily||uid()):undefined;
  change({_familyPath:{series:iv,label:v},_familyTarget:target,_splitFamily:split,_makeBase:undefined});
 }
 return <>
  <Field label={<LevelLabel level="IV" name={en?'Series':'系列名称'}/>}>
   <NameList seriesField disabled={!!row._sourceChange} placeholder={en?'Choose or enter a series':'选择已有系列或输入新名称'} value={title}
    options={options.map(series)} change={v=>select(v,name)}/>
  </Field>
  <Field label={<LevelLabel level="V" name={en?'Family name':'家族显示名称'}/>}>
   <NameList disabled={!!row._sourceChange} placeholder={uiName(row)||(en?'Model name':'型号名称')} value={name}
    options={names.map(label)} change={v=>select(title,v)}/>
  </Field>
  {current&&row._familyTarget?<small role="status">{en?'Only this model moves on save.':'保存后仅将当前型号移入所选家族。'}</small>:
   current&&row._splitFamily?<small role="status">{en?'Saving creates a new family for this model.':'保存后当前型号将独立为新家族。'}</small>:
   !current&&match?<small role="status">{en?'Saving adds the new model to the existing family.':'保存后将加入已有家族。'}</small>:null}
 </>;
}

export function FamilyMembership({state,row,change}:Edit){
 const en=useUiLanguage()==='en';
 return <section className="asset-fields" data-family-editor>
  <FamilyNames state={state} row={row} change={change}/>
  {row._makeBase&&<details open><summary>{en?'New base model':'新基本型号'} · {uiName(row)}</summary>
    <small>{en?'Other model names will be kept':'保留以下型号现有名称'}</small>
    {state.models.filter(m=>!m.deleted&&m.family_uid===(row._familyTarget||row.family_uid)&&m.model_uid!==row.model_uid)
      .map(m=><div key={m.model_uid}>{uiName(m)}</div>)}
  </details>}
  {(!row.is_base||row._familyTarget)&&!row._splitFamily&&<Button data-set-base disabled={!!row._sourceChange} appearance={row._makeBase?'secondary':'primary'}
    onClick={()=>change({_makeBase:row._makeBase?undefined:true})}>
   {row._makeBase?(en?'Undo base selection':'撤销基本型号选择'):(en?'Set as base model':'设为基本型号')}
  </Button>}
 </section>;
}

export function AddExisting({state,family,numbers,close,apply,create}:{
 state:State;family:Row;numbers:Record<string,string>;close:()=>void;create:()=>void;
 apply:(ids:Set<string>,split:boolean)=>Promise<void>
}){
 const en=useUiLanguage()==='en';
 const {families,bases}=useFamilies(state);
 const [selected,setSelected]=useState(new Set<string>());
 const [onlySelected,setOnlySelected]=useState(false);
 const [switching,setSwitching]=useState(false);
 function switchMode(){
  setSwitching(false);setSplit(!split);setSelected(new Set());setOnlySelected(false);setSearch('');setError('');
 }
 const [split,setSplit]=useState(false),[search,setSearch]=useState('');
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 const target=scope(family,bases.get(family.family_uid));
 const rows=state.models.filter(m=>!m.deleted&&families.has(m.family_uid)&&(split?
  m.family_uid===family.family_uid:m.family_uid!==family.family_uid&&scope(families.get(m.family_uid)!,m)===target));
 rows.sort((a,b)=>Number(!!b.is_base)-Number(!!a.is_base)||(numbers[a.model_uid]||'').localeCompare(numbers[b.model_uid]||''));
 const nextBase=split&&rows.find(m=>!selected.has(m.model_uid));
 const visible=rows.filter(m=>(!onlySelected||selected.has(m.model_uid))&&key([m.name_en,m.name_zh,m.author,m.model_uid,numbers[m.model_uid],path(families.get(m.family_uid)!)].join(' ')).includes(key(search)));
 const action=split?(en?'Detach models':'移出家族'):(en?'Add to family':'加入家族');
 async function submit(){
  setBusy(true);setError('');
  try{await apply(selected,split)}catch(e){setError(localizeMessage(String(e)));setBusy(false)}
 }
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open&&!busy)close()}}>
  <DialogSurface className="dialog-long" data-add-existing-dialog><DialogBody>
   <DialogTitle>{en?'Family members':'管理家族成员'}</DialogTitle>
   <DialogContent className="family-picker">
    <strong>{path(family)}</strong>
    <div className="mode-segments">{[false,true].map(mode=><button key={String(mode)} disabled={busy}
     data-split-mode={mode} aria-pressed={split===mode} className={split===mode?'active':''}
     onClick={()=>{if(mode!==split){if(selected.size)setSwitching(true);else switchMode()}}}>
     {mode?(en?'Detach models':'移出家族'):(en?'Add existing models':'添加已有型号')}</button>)}</div>
    <small>{split?(en?'Each selected model starts its own family. Keep at least one here.':'勾选的型号将各自独立为新家族，当前家族至少保留一个型号。'):
     (en?'Choose models from the same source country and position.':'可多选同来源国、同定位的型号。')}</small>
    {switching&&<div role="alert" className="family-switch">
     {en?'Clear the selection and switch?':'清空当前勾选并切换操作？'}
     <Button size="small" onClick={()=>setSwitching(false)}>{en?'Stay':'保留'}</Button>
     <Button size="small" onClick={switchMode}>{en?'Switch':'切换'}</Button>
    </div>}
    <div className="family-filter"><input type="search" data-family-search disabled={busy} value={search} placeholder={en?'Search name, number, family or author':'搜索名称、编号、家族或作者'} onChange={e=>setSearch(e.target.value)}/>
     <label><input type="checkbox" checked={onlySelected} onChange={e=>setOnlySelected(e.target.checked)}/>{en?'Selected only':'只看已选'} ({selected.size})</label>
    </div>
    <div className="family-columns"><span/><span>{en?'No.':'编号'}</span><span>{en?'Model':'型号'}</span><span>{en?'Current family':'原家族'}</span><span>{en?'Author':'作者'}</span></div>
    <div className="family-choices">
    {!visible.length&&<p>{en?'No matching models':'没有符合条件的型号'}{(search||onlySelected)&&<Button appearance="subtle" onClick={()=>{setSearch('');setOnlySelected(false)}}>{en?'Clear filters':'清空筛选'}</Button>}</p>}
    {visible.map(m=><label key={m.model_uid}>
     <input type="checkbox" disabled={busy} data-existing-model={m.model_uid} checked={selected.has(m.model_uid)}
      onChange={e=>{const next=new Set(selected);if(e.target.checked)next.add(m.model_uid);else next.delete(m.model_uid);setSelected(next)}}/>
     <span>{numbers[m.model_uid]||'—'}</span>
     <span><strong>{uiName(m)}</strong>{m.name_en!==uiName(m)&&<small>{m.name_en}</small>}</span>
     <span title={path(families.get(m.family_uid)!)}>{label(families.get(m.family_uid)!)}</span>
     <span title={m.author}>{m.author||'—'}</span>
    </label>)}
    </div>
    {nextBase&&rows[0]?.is_base&&selected.has(rows[0].model_uid)&&<small role="status">{en?'New base model':'移出后基本型号'} · {uiName(nextBase)}</small>}
    {error&&<div role="alert">{error}</div>}
   </DialogContent>
   <DialogActions><Button appearance="subtle" disabled={busy} onClick={create}>{en?'New variant':'新建改型'}</Button>
    <Button disabled={busy} onClick={close}>{en?'Cancel':'取消'}</Button>
    <Button data-join-existing appearance="primary" disabled={busy||switching||!selected.size||split&&selected.size===rows.length} onClick={()=>void submit()}>{action} ({selected.size})</Button>
   </DialogActions>
  </DialogBody></DialogSurface>
 </Dialog>;
}
