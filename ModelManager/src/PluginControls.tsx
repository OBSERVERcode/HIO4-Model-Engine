import {ExportSwitch,GroupSwitch} from './ExportSwitch';
import {Button} from '@fluentui/react-components';
import type {Row,State} from './api';
import {t,useUiLanguage} from './i18n';
import {hostId} from './hostCatalog';
import {positionCatalogue} from './positionCatalog';

type ControlProps={value:Row;change:(v:Row)=>void;disabled:boolean};
export function PluginControls({state,value,change,disabled}:ControlProps&{state:State}){
 const en=useUiLanguage()==='en';
 const host=hostId(state.project),utt=host==='utt';
 const groups:Row=value.filter_groups?.[host]||{};
 const extended=utt&&value.multi027&&(value.utt_extended_only??true);
 const enabled=(key:string)=>groups[key]??!(utt&&key==='I/infantry');
 const categories=value.multi027?positionCatalogue(state,'game'):[];
 const excluded=categories.flatMap(c=>c.children.filter((m:Row)=>!enabled(c.code+'/'+m.key)).map((m:Row)=>t(m.name)));
 const filtering=value.filter_enabled??true;
 const advanced=value.multi027||value.b2f;
 const sources=[['hide_host',en?'Host Mod':'宿主 Mod'],['hide_official',en?'Base game and DLC':'原版与官方 DLC']];
 const list=(c:Row)=>c.children.map((m:Row)=>c.code+'/'+m.key) as string[];
 const keys=categories.flatMap(list);
 function setKeys(keys:string[],on:boolean){
  const next={...groups};
  for(const key of keys)next[key]=on;
  change({...value,filter_groups:{...value.filter_groups,[host]:next}});
 }
 return <div className="export-stack plugin-controls">
  <section className="settings-block">
   <header><ExportSwitch label={en?'Model filters':'模型过滤'} data-filter-enabled checked={filtering} disabled={disabled} onChange={filter_enabled=>change({...value,filter_enabled})}/></header>
   {!filtering?<small className="setting-body">{en?'Off. Source and category choices are saved.':'已暂停过滤。保留原来的来源与分类设置。'}</small>:
    <fieldset className="setting-body" disabled={disabled}>
     {advanced?<label className="setting-select">{en?'Apply to':'过滤范围'}
      <select data-filter-scope value={extended?'extended':value.filter_scope??'imported'} onChange={e=>change({...value,filter_scope:e.target.value==='extended'?'imported':e.target.value,...(utt&&value.multi027?{utt_extended_only:e.target.value==='extended'}:{})})}>
       {utt&&value.multi027&&<option value="extended">{en?'UTT · imported tiers above vanilla':'UTT · 仅高于原版且有导入型号的档位'}</option>}
       <option value="imported">{en?'Equipment with visible imports':'有导入型号的装备'}</option>
       <option value="all">{en?'All equipment':'全部装备'}</option>
      </select>
     </label>:<small>{en?'Only equipment with visible imports.':'仅过滤有可见导入型号的装备。'}</small>}
     {extended&&<small>{en?'Keep vanilla and unknown tiers. Inherited models count.':'保留原版及无法比较的档位。继承型号也算导入。'}</small>}
     <div className="option-section">
      <GroupSwitch label={en?'Sources to hide':'屏蔽来源'} data-source-all values={sources.map(([key])=>value[key]??true)}
       onChange={on=>change({...value,hide_host:on,hide_official:on})}/>
      <div className="option-children">
       {sources.map(([key,label])=><ExportSwitch key={key} label={label} checked={value[key]??true}
        {...(key==='hide_host'?{'data-hide-host':true}:{'data-hide-official':true})} onChange={on=>change({...value,[key]:on})}/>)}
      </div>
     </div>
     {value.multi027&&<details className="tier-filters">
      <summary>{en?'Level II filters':'II 级分类屏蔽'} <small>{keys.length-excluded.length} / {keys.length}</small></summary>
      <small>{en?'On follows the filter scope. Off always keeps all tiers.':'开启时跟随过滤范围。关闭时保留该分类全部档位。'}</small>
      <GroupSwitch data-category-all label={en?'All categories':'全部分类'} values={keys.map(enabled)} onChange={on=>setKeys(keys,on)}/>
      <div className="export-scroll" role="region" tabIndex={0} aria-label={en?'Category filters':'分类开关'}>
       {categories.map(c=><div className="option-section" key={c.code}>
        <GroupSwitch data-major-filter={c.code} label={t(c.name)} values={list(c).map(enabled)} onChange={on=>setKeys(list(c),on)}/>
        <div className="option-children">{c.children.map((m:Row)=>{
         const key=c.code+'/'+m.key;
         return <ExportSwitch key={key} label={t(m.name)} data-filter-group={key} checked={enabled(key)}
          onChange={on=>setKeys([key],on)}/>;
        })}</div>
       </div>)}
      </div>
     </details>}
     {excluded.length>0&&<small className="filter-exempt" title={excluded.join(', ')}>{en?'Always keep · ':'全档保留 · '}{excluded.length>3?(en?excluded.length+' categories':excluded.length+' 项分类'):excluded.join(en?', ':'、')}</small>}
     {(extended||excluded.length>0)&&<small>{en?'Tier and category filters require the F5 plugin.':'分档和分类屏蔽需要 F5 插件。'}</small>}
    </fieldset>}
  </section>
  <section className="settings-block">
   <header><ExportSwitch data-multi027 label={en?'Combine enabled works':'多作品共存'} checked={!!value.multi027} disabled={disabled}
    onChange={multi027=>change({...value,multi027,b2f:false})}/></header>
   <fieldset className="setting-body" disabled={disabled}>
    {value.multi027?<ExportSwitch label={en?'Provide default models':'允许本作品设置默认型号'} data-provide-defaults checked={value.provide_defaults??true}
      onChange={provide_defaults=>change({...value,provide_defaults})} hint={en?'Last eligible work wins. Off adds choices only.':'后加载的有效作品优先。关闭后仅补充可选型号。'}/>:
     utt?<ExportSwitch label={en?'B-2f test export':'B-2f 实验导出'} checked={!!value.b2f} onChange={b2f=>change({...value,b2f})}/>:
     <small>{en?'Enable to combine multiple model packs.':'开启后可同时加载多个模型作品。'}</small>}
    {advanced&&<ExportSwitch data-merge-inherited label={en?'Merge inherited models in divisions':'编成列表合并继承副本'} checked={value.division_merge??true} onChange={division_merge=>change({...value,division_merge})}/>}
   </fieldset>
  </section>
 </div>;
}

export function DesignerControls({value,change,disabled}:ControlProps){
 const en=useUiLanguage()==='en';
 const overrides:Row[]=value.overrides||[];
 const fields=[['variant',en?'Create variant':'创建衍生型'],['model',en?'Model picker':'模型选择']];
 const patch=(index:number,part:Row)=>change({...value,overrides:overrides.map((r,i)=>i===index?{...r,...part}:r)});
 const buttons=value.buttons_enabled??true;
 return <section className="settings-block">
   <header><ExportSwitch data-buttons-enabled label={en?'Designer controls':'设计器与普通窗口按钮'} disabled={disabled} checked={buttons} onChange={buttons_enabled=>change({...value,buttons_enabled})}/></header>
   <fieldset className="setting-body" disabled={disabled||!buttons}>
    {fields.map(([key,label])=><ExportSwitch key={key} data-plugin-button={key} label={label} checked={value[key]??true} onChange={on=>change({...value,[key]:on})}/>)}
    <small>{en?'The picker requires variants. Equipment overrides the family and defaults.':'关闭衍生入口也会隐藏选模。具体装备设置优先于装备族和默认值。'}</small>
    <Button size="small" disabled={disabled||!buttons} onClick={()=>change({...value,overrides:[...overrides,{scope:'equipment',id:'',model:false}]})}>{en?'Add override':'添加例外'}</Button>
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
    <Button size="small" disabled={disabled||!buttons} onClick={()=>change({...value,overrides:overrides.filter((_,j)=>i!==j)})}>{en?'Remove':'移除'}</Button>
   </div>)}
  </fieldset>
  </section>;
}

export function LegacyPatchFilters({value,change,disabled}:ControlProps){
 const en=useUiLanguage()==='en';
 const filter=value.filter024||{};
 const filters:[string,string,string[],string[]][]=[
  ['mode',en?'When':'过滤时机',['all','imported','off'],['始终','有导入型号时','关闭']],
  ['source',en?'Source policy':'过滤规则',['patch_or_stock','managed','base','dlc','both'],['补丁优先，无命中保留官方','仅保留受管型号','屏蔽原版','屏蔽 DLC','屏蔽原版和 DLC']],
  ['icons',en?'Icons':'图标',['follow','keep'],['跟随过滤','保留原池']]
 ];
 const filtering=value.filter_enabled??true;
 return <details className="legacy-filter" data-legacy-filter><summary>{en?'Legacy patch filters':'旧版补丁过滤'}</summary>
   <p>{filtering?(en?'Only for the legacy UTT USA patch. Save before generating.':'仅用于旧版 UTT 美国专用补丁。请先保存导出设置。'):(en?'Model filters are paused.':'模型过滤总开关已关闭。')}</p>
   <div className="export-tools">
    {filters.map(([k,label,ids,labels])=><label key={k}>{label} <select disabled={disabled||!filtering} data-filter-024={k} value={filter[k]??ids[0]} onChange={e=>change({...value,filter024:{...filter,[k]:e.target.value}})}>
      {ids.map((id,i)=><option value={id} key={id}>{en?id:labels[i]}</option>)}
    </select></label>)}
   </div></details>;
}
