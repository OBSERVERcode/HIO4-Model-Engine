import Select from './SearchSelect';
import {useIllustratedImport} from './illustratedImport';
import {t as uiText,useUiLanguage} from './i18n';
import {useEffect,useState} from 'react';
import {Button,Checkbox,Dialog,DialogSurface,DialogTitle,DialogContent,DialogBody,DialogActions,Input,Field,Spinner} from '@fluentui/react-components';
import {useProjectBridge,clone,type Row,type Snapshot,type State} from './api';

const norm=(value:string)=>value.toUpperCase().replace(/[ ‐‑‒–—−-]/g,'');
export function SeriesEditor({state,series,close,save}:{state:State;series:Row;close:()=>void;save:(s:State,label:string)=>Promise<unknown>}){
 const en=useUiLanguage()==='en';
 const [title,set]=useState(series.name as string),[error,fail]=useState(''),[busy,lock]=useState(false);
 const ids=new Set<string>(series.items.map(([id]:[string,Row[]])=>id));
 const family=state.families.find(f=>ids.has(f.family_uid))!;
 const targets=state.families.filter(f=>!f.deleted&&!ids.has(f.family_uid)&&f.country_uid===family.country_uid&&
    f.major_class===family.major_class&&f.subrange===family.subrange&&norm(f.series_name||f.name_en||f.name_zh||'')===norm(title));
 async function submit(){
   lock(true);
   const next=clone(state);
   for(const row of [...next.families,...next.models.filter(m=>m.is_base)])if(ids.has(row.family_uid)){
     row.series_name=title.trim();row.manual_series=true;
   }
   try{await save(next,'编辑型号系列');close();}catch(e){fail(String(e));}finally{lock(false);}
 }
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open&&!busy)close();}}>
  <DialogSurface className="series-drawer" style={{marginRight:0,maxWidth:450,height:'100vh',maxHeight:'100vh',borderRadius:0}}>
   <DialogBody style={{height:'100%'}}><DialogTitle>{uiText("编辑型号系列")}</DialogTitle>
    <DialogContent><div className="asset-fields">
     <strong>{series.tag} · {series.name}</strong>
     <Field label={uiText("系列名称")} required><Input data-series-title value={title} maxLength={96} onChange={(_,d)=>set(d.value)}/></Field>
     <small>{uiText("本次修改")} {ids.size} {(en?'families. Models and resource IDs are retained.':'个家族。保留各型号和资源标识。')}</small>
     {targets.length>0&&<p role="alert">{(en?'Families with the same name and position will merge.':'该系列已存在。保存后，同一定位下 V 级名称也相同的家族将自动合并。')}</p>}
     {state.families.filter(f=>ids.has(f.family_uid)).map(f=><span key={f.family_uid}>{f.name_zh||f.name_en}</span>)}
     {error&&<span role="alert">{error}</span>}
    </div></DialogContent>
    <DialogActions><Button disabled={busy} onClick={close}>{uiText("取消")}</Button>
     <Button appearance="primary" data-save-series disabled={busy||!title.trim()||title.trim()===series.name} onClick={submit}>{busy&&<Spinner size="extra-tiny"/>}{targets.length?(en?'Confirm merge':'确认合并'):(en?'Save series':'保存系列')}</Button>
    </DialogActions>
   </DialogBody>
  </DialogSurface>
 </Dialog>;
}

export function SavedModels({revision,close,done}:{revision:number;close:()=>void;done:(s:Snapshot,n:number)=>void}){
 const bridge=useProjectBridge();
 const illustrated=useIllustratedImport();
 const [single,setSingle]=useState(false);
 const [choices,options]=useState<Row[]>([]),[uid,pick]=useState('');
 async function chooseProject(key:string){
   set([key]);options([]);pick('');lock(true);fail('');report(undefined);
   try{options((await bridge<Row>('saved_models',{revision,keys:[key],choices:true})).items);}
   catch(e){fail(String(e));}finally{lock(false);}
 }
 const [rows,list]=useState<Row[]>([]),[keys,set]=useState<string[]>([]),[summary,report]=useState<Row>();
 const [busy,lock]=useState(false),[error,fail]=useState('');
 async function load(){
   lock(true);report(undefined);fail('');set([]);options([]);pick('');
   try{list((await bridge<Row>('saved_models',{revision,list:true})).items);}
   catch(e){fail(String(e));}finally{lock(false);}
 }
 useEffect(()=>{void load();},[revision]);
 async function check(commit:boolean){
   lock(true);fail('');
   try{
     const r=commit?await illustrated.run('saved_models',{keys,revision,commit,model_uid:single?uid:undefined}):await bridge<Row>('saved_models',{keys,revision,commit,model_uid:single?uid:undefined});
     if(commit&&r.snapshot)done(r.snapshot,r.added);else report(r);
   }catch(e){fail(String(e));report(undefined);}finally{lock(false);}
 }
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open&&!busy)close();}}>
  <DialogSurface data-saved-models style={{maxWidth:750}}><DialogBody>
   <DialogTitle>{uiText("添加现有项目数据")}</DialogTitle>
   <DialogContent><div className="asset-fields">
    <Checkbox checked={single} disabled={busy} label={uiText("仅选一个型号")} onChange={(_,d)=>{
      setSingle(!!d.checked);set([]);options([]);pick('');fail('');report(undefined);
    }}/>
    <p>{single?uiText("从已保存项目选择"):uiText("勾选已保存的模型项目。扫描结果需先合并到来源项目并保存。只读取已保存数据，不重新扫描 Mod。")}</p>
    {!rows.length&&!busy&&<p>{uiText("项目库中还没有可添加的其他项目。")}</p>}
    {single?<><Select disabled={busy} value={keys[0]||''} onChange={e=>void chooseProject(e.target.value)}>
      <option value="" disabled>{uiText("请选择一个来源项目")}</option>
      {rows.map(r=><option key={r.key} disabled={!r.count} value={r.key}>{r.name} · {r.host} · {r.count}</option>)}
     </Select><Select disabled={busy||!choices.length} value={uid} onChange={e=>{report(undefined);pick(e.target.value);}}>
      <option value="" disabled>{uiText("仅选一个型号")}</option>
      {choices.map(m=><option key={m.model_uid} value={m.model_uid}>{[m.name_zh,m.name_en,m.author].filter(Boolean).join(' · ')}</option>)}
     </Select></>:rows.map(r=><Checkbox key={r.key} disabled={busy||!r.count} checked={keys.includes(r.key)}
      label={<span title={r.file}>{r.name}　·　{r.host}　·　{r.count} {uiText("个型号　·　修订")} {r.revision}</span>}
      onChange={(_,v)=>{report(undefined);set(v.checked?[...keys,r.key]:keys.filter(k=>k!==r.key));}}/>)}
    <small>{uiText("保留当前宿主。导入型号、家族、图标、来源引用和国家分配，不替换项目设置。跨宿主会重新匹配定位，不沿用原宿主的选档和共享规则。请保留素材和本地资源库。")}</small>
    {busy&&<Spinner size="small" label={illustrated.progress||uiText("正在核对项目")}/>}
    {summary&&<>
     {summary.reports.map((r:Row,i:number)=><div className="card" key={i}>
      <strong>{r.source}</strong><p>{uiText("候选")} {r.added}　{uiText("已跳过重复")} {r.duplicates}　{uiText("未分类")} {r.unclassified}　{uiText("未编号")} {r.unnumbered}　{uiText("图标")} {r.icons}　{uiText("分配")} {r.deployments}</p>
      {!!r.conflicts.length&&<small>{uiText("同名实体来自不同目录，请核对覆盖顺序 ·")} {r.conflicts.slice(0,5).join('、')}</small>}
     </div>)}
     <strong data-merge-count>{uiText("去重后新增")} {summary.added} {uiText("个型号，已有编号变化")} {summary.renumbered} {uiText("项。添加后可撤销。")}</strong>
    </>}
    {error&&<span role="alert" className="import-error">{error}</span>}
   </div></DialogContent>
   <DialogActions>
    <Button onClick={load} disabled={busy}>{uiText("刷新")}</Button>
    <Button onClick={close} disabled={busy}>{uiText("取消")}</Button>
    <Button disabled={!keys.length||busy||!!single&&!uid} onClick={()=>check(false)}>{uiText("预检添加")}</Button>
    <Button appearance="primary" disabled={!summary?.added||busy} onClick={()=>check(true)}>{uiText("确认添加")}</Button>
   </DialogActions>
  </DialogBody></DialogSurface>
 </Dialog>;
}
