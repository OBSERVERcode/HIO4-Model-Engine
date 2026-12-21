import {Button} from '@fluentui/react-components';
import type {Row} from './api';
import {useUiLanguage} from './i18n';

export function PluginControls({value,change,utt,disabled}:{value:Row;change:(v:Row)=>void;utt:boolean;disabled:boolean}){
 const en=useUiLanguage()==='en';
 const overrides:Row[]=value.overrides||[];
 const fields=[['variant',en?'Create variant':'创建衍生型'],['model',en?'Model picker':'模型选择']];
 const filter=value.filter024||{};
 const patch=(index:number,part:Row)=>change({...value,overrides:overrides.map((r,i)=>i===index?{...r,...part}:r)});
 const filters:[string,string,string[],string[]][]=[
  ['mode',en?'When':'过滤时机',['all','imported','off'],['始终','有导入型号时','关闭']],
  ['source',en?'Source policy':'过滤规则',['patch_or_stock','managed','base','dlc','both'],['补丁优先，无命中保留官方','仅保留受管型号','屏蔽原版','屏蔽 DLC','屏蔽原版和 DLC']],
  ['icons',en?'Icons':'图标',['follow','keep'],['跟随过滤','保留原池']]
 ];
 return <section className="export-panel plugin-controls">
  <header><strong>{en?'Model filters':'模型过滤'}</strong><small>{en?'Enhanced Mods':'插件增强 Mod'}</small></header>
  <div className="export-scroll" tabIndex={0} aria-label={en?'Model filters':'模型过滤'} role="region">
  <fieldset disabled={disabled}>
   <div className="mod-note">
    <label><input type="checkbox" data-multi027 checked={!!value.multi027} onChange={e=>change({...value,multi027:e.target.checked,b2f:false})}/> {en?'0.9.27 F4 · combine enabled works (F3 plugin)':'0.9.27 F4 · 多作品共存与自动识别（F3 插件）'}</label>
    {value.multi027&&<><label><input type="checkbox" data-provide-defaults checked={value.provide_defaults??true} onChange={e=>change({...value,provide_defaults:e.target.checked})}/> {en?'Provide default models':'允许本作品设置默认型号'}</label>
    <small>{en?'Last eligible work wins per equipment. Clear for supplemental models only.':'同国、同装备和定位以后加载的有效作品为准。取消后仅补充可选型号。'}</small></>}
    {utt&&!value.multi027&&<label><input type="checkbox" checked={!!value.b2f} onChange={e=>change({...value,b2f:e.target.checked})}/> {en?'B-2f test export · shared model filters':'B-2f 实验导出 · 设计器与单位编成共用过滤'}</label>}
    {(value.b2f||value.multi027)?<><div className="filter-options">
      <label>{en?'Apply to':'过滤范围'} <select data-filter-scope value={value.filter_scope??'imported'} onChange={e=>change({...value,filter_scope:e.target.value})}>
       <option value="imported">{en?'Visible imports, including inherited models':'有导入型号的装备（含科技继承）'}</option>
       <option value="all">{en?'All equipment':'全部装备'}</option>
      </select></label>
      <label><input data-merge-inherited type="checkbox" checked={value.division_merge??true} onChange={e=>change({...value,division_merge:e.target.checked})}/> {en?'Merge inherited copies in division templates':'编成列表合并继承副本'}</label>
    </div><small>{en?'Explicit model references and saved selections are kept.':'保留主动引用的型号及已有选择。全部装备也过滤未导入新型号的列表。'}</small></>:<b>{en?'Filter visible imports, including inherited models':'当前装备有导入模型可选时过滤（含科技继承）'}</b>}
    <div className="filter-options">
     <label><input data-hide-host type="checkbox" checked={value.hide_host??true} onChange={e=>change({...value,hide_host:e.target.checked})}/> {en?'Hide host Mod models':'过滤宿主 Mod 的模型'}</label>
     <label><input data-hide-official type="checkbox" checked={value.hide_official??true} onChange={e=>change({...value,hide_official:e.target.checked})}/> {en?'Hide base game and official DLC models':'过滤原版模型（含官方 DLC）'}</label>
    </div>
    <small>{en?'Uncheck both to keep existing models. Unknown entities are kept.':'两项都不勾选时保留原有模型。宿主定义的同名实体按宿主处理，来源不明的模型保留。无插件时沿用游戏国家池。'}</small>
   </div>
  </fieldset>
  <fieldset disabled={disabled}>
   <legend>{en?'Designer controls':'设计器与普通窗口的按钮'}</legend>
   <div className="export-tools">
    {fields.map(([k,label])=><label key={k}><input type="checkbox" data-plugin-button={k}
      checked={value[k]??true} onChange={e=>change({...value,[k]:e.target.checked})}/>{label}</label>)}
    <Button size="small" disabled={disabled} onClick={()=>change({...value,overrides:[...overrides,{scope:'equipment',id:'',model:false}]})}>
      {en?'Add override':'添加例外'}
    </Button>
   </div>
   <small>{en?'Equipment overrides family and defaults. Disabling variants hides model selection. The host must supply the window.':'具体装备优先于装备族，再使用默认值。关闭衍生入口会同时隐藏选模。增强 Mod 沿用宿主提供的窗口。'}</small>
   {overrides.map((r,i)=><div className="export-tools" key={i}>
    <select aria-label={en?'Scope':'例外范围'} value={r.scope} onChange={e=>patch(i,{scope:e.target.value})}>
     <option value="equipment">{en?'Equipment':'具体装备'}</option>
     <option value="family">{en?'Family':'装备族'}</option>
    </select>
    <input aria-label={en?'Equipment ID':'装备或装备族 ID'} placeholder={r.scope==='family'?'artillery_equipment':'artillery_equipment_2'}
     value={r.id} onChange={e=>patch(i,{id:e.target.value.trim()})}/>
    {fields.map(([k,label])=><label key={k}>{label} <select value={r[k]===undefined?'':String(r[k])} onChange={e=>patch(i,{[k]:e.target.value===''?undefined:e.target.value==='true'})}>
     <option value="">{en?'Inherit':'继承'}</option><option value="true">{en?'On':'开'}</option><option value="false">{en?'Off':'关'}</option>
    </select></label>)}
    <Button size="small" disabled={disabled} onClick={()=>change({...value,overrides:overrides.filter((_,j)=>i!==j)})}>{en?'Remove':'移除'}</Button>
   </div>)}
   {utt&&<details><summary>{en?'Legacy UTT USA patch only':'旧版 UTT 美国专用补丁的过滤设置'}</summary><div className="export-tools">
    {filters.map(([k,label,ids,labels])=><label key={k}>{label} <select data-filter-024={k} value={filter[k]??ids[0]} onChange={e=>change({...value,filter024:{...filter,[k]:e.target.value}})}>
      {ids.map((id,i)=><option value={id} key={id}>{en?id:labels[i]}</option>)}
    </select></label>)}
   </div></details>}
   <small>{en?'Only generated patches use these options. Native-only output ignores plugin settings.':'仅用于生成插件补丁。纯原生输出和单国 B 输入不应用这些开关。'}</small>
  </fieldset>
  </div>
 </section>;
}
