import {revealTreeItem} from './revealTreeItem';
import {t as uiText} from './i18n';
import {recipients} from './CountrySharing';
import {fields,filters,filterName} from './sharingFilters';
import {t} from './i18n';
import {useProjectId} from './api';
import SidebarResize from './SidebarResize';
import CodeName from './CodeName';
import {useDisclosure} from './DisclosureSettings';
import {groupFlagYear} from './flagYears';
import {CountryIdentity} from './CountryLanguage';
import {reviewFilters} from './classificationReview';
import {modelPositionResolver,type ModelView} from './modelPosition';
import PositionNavigation from './PositionNavigation';

import { useState,useLayoutEffect,useMemo,useRef } from 'react';
import { Button } from '@fluentui/react-components';
import { Document24Regular, Settings16Regular, Beaker24Regular, Box24Regular, Organization24Regular, FolderArrowUp24Regular, Link24Regular, Play24Regular, Settings24Regular, ChevronDown16Regular, ChevronRight16Regular } from '@fluentui/react-icons';
import type { State } from './api';
function ProjectIcon(){
 return <span className="project-settings-icon"><Document24Regular/><Settings16Regular/></span>;
}
export default function ProjectNavigation({sharing,selected,usage,modelView,flags,open,page,onPage,state,country,branch,onFilter,contextFilter,onContextFilter}: {
 selected:string|null;sharing:Map<string,Set<string>>;usage?:boolean;modelView:ModelView; flags?:Record<string,string>;contextFilter:string;onContextFilter:(value:string)=>void;open:boolean;onToggle:()=>void;page:string;onPage:(page:any)=>void;state?:State;country:string;branch:string;onFilter:(country:string,branch:string)=>void;
}) {
 const projectId=useProjectId();
 const countryButton=useRef<HTMLButtonElement>(null);
 useLayoutEffect(()=>{
    if(!open)return;
    if(page==='models')revealTreeItem(countryButton.current);
    if(page==='game')revealTreeItem(document.getElementById('gi-nav-'+projectId)?.querySelector('[data-role][aria-pressed=true]'));
 },[open,page,country,projectId]);

 const disclosure=useDisclosure();
 const closed={has:(key:string)=>!disclosure.isOpen(key)};
 const toggle=disclosure.toggle;
 const view=page==='models'||page==='preparation'?modelView:'reality';
 const position=useMemo(()=>state?modelPositionResolver(state,view):undefined,[state,view]);
 const marks=position?.marks;
 const majorLabels:Record<string,string>=Object.fromEntries(position?.categories.map(c=>[c.code,c.name])||[]);
 const familyIndex=new Map(state?.families.map(f=>[f.family_uid,f]));
 const modelFamily=(m:any)=>familyIndex.get(m.family_uid)||m.pending_family;
 const placements=new Map(state?.models.map(m=>[m.model_uid,position?.(modelFamily(m),m)]));
 const placement=(m:any)=>placements.get(m.model_uid);
 const countryTag=(m:any)=>state?.countries.find(c=>c.country_uid===modelFamily(m)?.country_uid)?.source_tag||'GEN';
 const indexed=new Map<string,State['models']>();
 const used=recipients(usage?state?.deployments||[]:[]);
 for(const m of state?.models||[]){
   if(m.deleted||modelFamily(m)?.deleted)continue;
   for(const tag of usage?new Set(used.get(m.model_uid)?.map(d=>d.game_tag)): [countryTag(m)]){
     if(!indexed.has(tag))indexed.set(tag,[]);
     indexed.get(tag)!.push(m);
   }
 }
 const countryModels=(tag:string)=>indexed.get(tag)||[];
 const countries=(usage?[...indexed.keys()].map(tag=>({source_tag:tag,game_tag:tag,country_uid:tag})):state?.countries.filter(c=>countryModels(c.source_tag).length||state.families.some(f=>!f.deleted&&f.country_uid===c.country_uid))||[]).sort((a,b)=>
   a.source_tag.localeCompare(b.source_tag)
 );

 const unassigned=state?.models.filter(m=>!m.deleted&&!modelFamily(m)?.deleted&&placement(m)?.unclassified&&(!usage||sharing.get('all')?.has(m.model_uid))).length||0;
 const missing=state?.models.filter(m=>!m.deleted&&!modelFamily(m)?.deleted&&placement(m)?.unmapped&&(!usage||sharing.get('all')?.has(m.model_uid))).length||0;
 const generic=countries.find(c=>c.source_tag==='GEN');
 const renderAxis=(axis:typeof fields[number])=>{
   const key='share/'+axis;
   const expanded=!closed.has(key);
   const entries=[...sharing.keys()].filter(k=>k.startsWith(key+'/')).sort();
   return <div className="sharing-branch" key={key}>
     <button type="button" data-usage-axis={axis} aria-expanded={expanded} className={'country-block '+(branch===key?'tree-selected':'')}
       onClick={()=>{toggle(key);onFilter('all',key)}}>
       {expanded?<ChevronDown16Regular/>:<ChevronRight16Regular/>}
       <span>{uiText(filters[axis])}</span><small className="nav-count">{sharing.get(key)?.size||0}</small>
     </button>
     {expanded&&entries.map(k=><button type="button" data-usage-value={k} key={k}
       className={'branch-block '+(branch===k?'tree-selected':'')} onClick={()=>onFilter('all',k)}>
       <span>{filterName(k,state?.project.country_groups).slice(uiText(filters[axis]).length+3)}</span><small className="nav-count">{sharing.get(k)?.size}</small>
     </button>)}
     {expanded&&!entries.length&&<small>{uiText("暂无分配")}</small>}
   </div>
 };
 const renderCountry=(c:typeof countries[number])=><div key={c.country_uid} className={c.source_tag==="GEN"?"gen-section":undefined}>
   <button data-country={c.source_tag} ref={country===c.source_tag?countryButton:null} className={`country-block ${country===c.source_tag?'tree-selected':''}`} aria-expanded={!closed.has(c.source_tag)} onClick={()=>{toggle(c.source_tag);onPage(page);onFilter(c.source_tag,'all');}}>{closed.has(c.source_tag)?<ChevronRight16Regular/>:<ChevronDown16Regular/>}<CountryIdentity tag={c.game_tag||c.source_tag} project={state?.project} year={groupFlagYear(countryModels(c.source_tag),selected,familyIndex)}/><small className="nav-count">{countryModels(c.source_tag).length}</small></button>
   {!closed.has(c.source_tag)&&<button className={`branch-block ${country===c.source_tag&&branch==='X'?'tree-selected':''}`} onClick={()=>onFilter(c.source_tag,'X')}><CodeName code="X" name={t('未分类')}/><small className="nav-count">{countryModels(c.source_tag).filter(m=>placement(m)?.unclassified).length}</small></button>}
   {!closed.has(c.source_tag)&&Object.entries(majorLabels).filter(([key])=>key!=='X').map(([key,label])=>{const count=countryModels(c.source_tag).filter(m=>placement(m)?.major_class===key).length;return <button key={key} className={`branch-block ${country===c.source_tag&&branch===key?'tree-selected':''}`} onClick={()=>{onPage(page);onFilter(c.source_tag,key);}}><CodeName level="I" code={key} badge={marks?.get(key)} name={label}/><small className="nav-count">{count}</small></button>;})}
  </div>;

 return <aside className={`project-nav ${open?'expanded':'collapsed'}`}>
  <div className="sidebar-panels">
  <div className="nav-rail">
    {([['models',Box24Regular,t("模型管理")],['preparation',FolderArrowUp24Regular,t("批量导入")],['game',Beaker24Regular,t('游戏界面配置')],['library',Link24Regular,t("装备定位")],['ordering',Organization24Regular,t("宏观管理")],['project',ProjectIcon,t('项目设置')],['build',Play24Regular,t("Mod 导出")]] as const).map(([key,Icon,label])=><Button key={key} appearance={page===key||(key==='preparation'&&page==='assets')||(key==='library'&&page==='reality')?'primary':'subtle'} icon={<Icon/>} disabled={key==='preparation'&&(!state||page==='preparation')} aria-current={page===key?'page':undefined} data-project-settings={key==='project'||undefined} data-mod-export={key==='build'||undefined} aria-label={label} title={label} onClick={()=>onPage(key)}/>)}<Button className="rail-settings" appearance={page==='settings'?'primary':'subtle'} icon={<Settings24Regular/>} aria-label={t("设置")} title={t("设置")} onClick={()=>onPage('settings')}/></div>
  {page!=='models'&&page!=='preparation'&&<div className="nav-tree" inert={!open}><strong>{{game:t('游戏界面配置'),assets:t("批量导入"),preparation:t("批量导入"),library:t("装备定位"),reality:t("装备定位"),ordering:t("宏观管理"),project:t("项目设置"),build:t("Mod 导出"),settings:t("设置")}[page]}</strong>{page==='game'?<div id={'gi-nav-'+projectId}/> :page==='library'||page==='reality'?<>
    <div className="position-switch" role="group" aria-label={t("装备定位")}>
      <button type="button" aria-pressed={page==='reality'} title={t("现实定位")} onClick={()=>{if(page!=='reality')onPage('reality');}}>{t("现实定位")}</button>
      <button type="button" aria-pressed={page==='library'} title={t("游戏定位与链路")} onClick={()=>{if(page!=='library')onPage('library');}}>{t("游戏定位")}</button>
    </div>
    {state&&<div><PositionNavigation state={state} mode={page==='reality'?'reality':'game'} value={contextFilter} onChange={onContextFilter}/></div>}
  </>:page==='project'?<button type="button" data-project-function="list-export" className={contextFilter==='list-export'?'tree-selected':''} aria-current={contextFilter==='list-export'?'page':undefined} onClick={()=>onContextFilter('list-export')}>{t('列表导出')}</button>:page==='ordering'?<><button className={contextFilter!=='countries'?'tree-selected':''} onClick={()=>onContextFilter('classes')}>{t("军种分类")}</button><button className={contextFilter==='countries'?'tree-selected':''} onClick={()=>onContextFilter('countries')}>{t("国家管理")}</button></>:<p>{page==='assets'?t("提取模型和设计器图标及其依赖。"):page==='preparation'?t("扫描模型、整理依赖，确认后合并到主项目。"):page==='build'?t("选择原生或增强模式，检查并导出作品。"):t("外观、项目路径与游戏目录。")}</p>}</div>}
  {(page==='models'||page==='preparation')&&<div className="nav-tree" inert={!open}><strong className="nav-heading">{page==='preparation'?t("批量导入"):t("模型管理")}<button aria-label={t("全部国家与装备类别")} className={country==='all'&&branch==='all'?'tree-selected':''} onClick={()=>{onPage(page);onFilter('all','all');}}>{t('全部')}</button></strong>
    {(page==='models'||page==='preparation')&&<button data-unassigned className={branch==='X'&&country==='all'?'tree-selected':''} onClick={()=>onFilter('all','X')}><CodeName code="X" name={t("各国未分类汇总")}/><small className="nav-count">{unassigned}</small></button>}
    <button data-unmapped className={branch==='unmapped'&&country==='all'?'tree-selected':''} onClick={()=>onFilter('all','unmapped')}><span>{t('当前宿主未映射')}</span><small className="nav-count">{missing}</small></button>
    {page==='models'&&!usage&&state&&<details className="model-review"><summary>{t('分类与署名复核')}</summary>
     {reviewFilters.map(({key,label,matches:test})=>{
      return <button key={key} data-review={key} className={'branch-block '+(branch===key?'tree-selected':'')} onClick={()=>onFilter('all',key)}>
       <span>{t(label)}</span><small className="nav-count">{state.models.filter(m=>!m.deleted&&!modelFamily(m)?.deleted&&test(m)).length}</small>
      </button>;
     })}
    </details>}
    {generic?renderCountry(generic):page==='models'&&renderCountry({source_tag:'GEN',game_tag:'GEN',country_uid:'GEN'})}
    {usage&&fields.filter(k=>k!=='countries').map(renderAxis)}
    {usage&&<div className="sharing-countries" data-usage-axis="countries">{filters.countries}</div>}
    {countries.filter(c=>c.source_tag!=='GEN').map(renderCountry)}
  </div>}
  </div>
  {open&&<SidebarResize/>}
 </aside>;
}
