import {t as uiText} from './i18n';
import {useState} from 'react';
import {Button} from '@fluentui/react-components';
import type {Row} from './api';

export const scopes:Record<string,string>={
 countries:'指定国家或国家组',default:'全球 · default',europe:'欧洲',asia:'亚洲',africa:'非洲',
 north_america:'北美洲',south_america:'南美洲',australia:'大洋洲',middle_east:'中东'
};
type Props={value:Row;change:(value:Row)=>void;fixed?:boolean;groupData?:Row};
export function CrossFields({value,change,fixed,groupData={}}:Props){
 const selected:string[]=(value.groups||'').split(/[\s,，、]+/).filter(Boolean);
 const [initial]=useState(selected);
 const choices=[...new Set([...initial,...selected,...Object.keys(groupData)])];
 const set=(k:string,v:string)=>change({...value,[k]:v});
 const field=(k:string,label:string,hint:string)=><label>{uiText(label)}
  <input data-cross={k} value={value[k]||''} placeholder={uiText(hint)} onChange={e=>set(k,e.target.value)}/>
 </label>;
 const mode=value.mode||'managed';
 return <div className="cross-fields">
   {!fixed&&<>
    <label>{uiText("接收范围")}<select data-cross="scope" value={value.scope} onChange={e=>{
     const {countries,groups,exclude,...rest}=value;
     change({...rest,scope:e.target.value});
    }}>{Object.entries(scopes).map(([k,label])=><option value={k} key={k}>{uiText(label)}</option>)}</select></label>
    {value.scope==='countries'&&<>
     {field('countries','国家','USA CAN GER')}
     {!!choices.length&&<div className="rule-groups">{uiText("国家组")}
      {choices.map(id=><label key={id}><input type="checkbox" checked={selected.includes(id)}
       onChange={e=>set('groups',(e.target.checked?[...selected,id]:selected.filter(x=>x!==id)).join(' '))}/>
       {groupData[id]?.name||id}</label>)}
     </div>}
     {field('exclude','排除','从当前名单中排除')}
    </>}
   </>}
   <label>{uiText("分配方式")}<select data-cross="mode" value={mode} onChange={e=>set('mode',e.target.value)}>
     <option value="managed">{uiText("插件联动 · 名称、图标、模型")}</option>
     <option value="native">{uiText("原生池 · 模型和图标")}</option>
     <option value="models">{uiText("原生池 · 仅模型")}</option>
     <option value="icons">{uiText("原生池 · 仅图标")}</option>
   </select></label>
   {field('equipment',mode==='managed'?'具体装备 ID':'装备 ID 或原型',fixed?'留空跟随本国科技定位':'留空跟随来源国科技定位')}
   {value.equipment?.trim()&&<small>{uiText("指定装备跳过科技匹配，保留型号和单档配置。手填资源优先。")}</small>}
   {value.equipment?.trim()&&mode==='managed'&&field('icon','图标路径','单一图标可自动匹配 · gfx/…dds')}
   {value.original_site&&mode==='managed'&&<>
     {field('original_zh','此范围中文名','留空继承型号')}
     {field('original_en','此范围英文名','留空继承型号')}
   </>}
   {mode!=='managed'&&<>
     {mode!=='icons'&&field('native_models','原生模型列表','留空跟随型号 · 多个实体用空格分隔')}
     {mode!=='models'&&field('native_icons','原生图标列表','留空跟随图标 · GFX 名或 DDS 路径')}
     <small>{uiText("原生池保留资源顺序。同池图标按从低到高填写。")}</small>
   </>}
   <small>{uiText("模型和图标按年代与型号族自动排序。各接收国的最终权重见导出检查。")}</small>
   {field('ideologies','意识形态','democratic neutrality')}
   {field('cultures','图形文化','western_european_gfx')}
   {field('sub_units','子单位','armor wheel_tank')}
   <label>{uiText("原生条件 · limit")}<textarea rows={2} data-cross="limit" value={value.limit||''} placeholder={'has_dlc = "Thunder at Our Gates"'} onChange={e=>set('limit',e.target.value)}/></label>
   <small>{uiText("列表用空格或逗号分隔，留空不限。各项须同时满足。limit 只填括号内的触发器。")}</small>
 </div>
}

export function ScopeRules({rules,update,groupData}:{groupData:Row;rules:Row[];update:(rules:Row[])=>void}){
 return <div className="cross-scopes">
   <small>{uiText("按名单、大洲或全球调用源型号。由游戏匹配，不逐国复制。GEN 仅表示通用库。")}</small>
   {rules.map((r,i)=>{
     const change=(value:Row)=>update(rules.map((x,j)=>i===j?value:x));
     return <details key={r.id} open>
       <summary>{i+1} · {scopes[r.scope]} {[r.countries,...(r.groups||'').split(/[\s,，、]+/).map((id:string)=>groupData[id]?.name||id)].filter(Boolean).join(' · ')} {r.enabled===false?'（停用）':''}</summary>
       {r.original_site&&<small style={{overflowWrap:'anywhere'}}>{uiText("来源 ·")} {r.original_site.kind} · {r.original_site.file} ({r.original_site.line})</small>}
       <div className="share-head"><label><input type="checkbox" checked={r.enabled!==false} onChange={e=>change({...r,enabled:e.target.checked})}/>{uiText("启用")}</label>
       <Button size="small" onClick={()=>update(rules.filter(x=>x!==r))}>{uiText("移除范围")}</Button></div>
       <CrossFields groupData={groupData} value={r} change={change}/>
     </details>
   })}
 </div>
}
