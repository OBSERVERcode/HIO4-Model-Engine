import {t as uiText} from './i18n';
import {unclassified} from './preparationView';
import {recipients} from './CountrySharing';
import {fields,filters,filterName} from './sharingFilters';
import {t} from './i18n';
import {useProjectId} from './api';
import SidebarResize from './SidebarResize';
import CodeName from './CodeName';
import {useDisclosure} from './DisclosureSettings';
import {CountryIdentity} from './CountryLanguage';
import {hostMarks} from './hostCatalog';
import {modelPositionResolver,viewRows,type ModelView} from './modelPosition';
import PositionNavigation from './PositionNavigation';

import { useState,useLayoutEffect,useRef } from 'react';
import { Button } from '@fluentui/react-components';
import { WindowApps24Regular, Box24Regular, FolderOpen24Regular, FolderArrowUp24Regular, Link24Regular, Play24Regular, Settings24Regular, ChevronDown16Regular, ChevronRight16Regular } from '@fluentui/react-icons';
import type { State } from './api';
import {positionCatalogue} from './positionCatalog';
export default function ProjectNavigation({sharing,usage,modelView,flags,open,page,onPage,state,country,branch,onFilter,contextFilter,onContextFilter}: {
 sharing:Map<string,Set<string>>;usage?:boolean;modelView:ModelView; flags?:Record<string,string>;contextFilter:string;onContextFilter:(value:string)=>void;open:boolean;onToggle:()=>void;page:string;onPage:(page:any)=>void;state?:State;country:string;branch:string;onFilter:(country:string,branch:string)=>void;
}) {
 const projectId=useProjectId();
 const countryButton=useRef<HTMLButtonElement>(null);
 useLayoutEffect(()=>{
    if(page==='models')countryButton.current?.scrollIntoView({block:'nearest'});
 },[page,country]);

 const disclosure=useDisclosure();
 const closed={has:(key:string)=>!disclosure.isOpen(key)};
 const toggle=disclosure.toggle;
 const view=page==='models'?modelView:'reality';
 const marks=state?hostMarks(state,view==='game'):undefined;
 const position=state?modelPositionResolver(state,view):undefined;
 const majorLabels:Record<string,string>=Object.fromEntries(state?positionCatalogue(state,'reality').map(c=>[c.code,c.name]):[]);
 const familyIndex=new Map(state?.families.map(f=>[f.family_uid,f]));
 const modelFamily=(m:any)=>familyIndex.get(m.family_uid)||m.pending_family;
 const review=state?.project.registration_review==='UTT 1.1' && page==='models';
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

 const unassigned=state?.models.filter(m=>!m.deleted&&!modelFamily(m)?.deleted&&(page==='preparation'?unclassified(m):!m.reality_role&&!modelFamily(m)?.reality_role)&&(!usage||sharing.get('all')?.has(m.model_uid))).length||0;
 const missing=state?.models.filter(m=>!m.deleted&&!modelFamily(m)?.deleted&&!!(m.reality_role||modelFamily(m)?.reality_role)&&!m.route_uid&&(!usage||sharing.get('all')?.has(m.model_uid))).length||0;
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
   <button data-country={c.source_tag} ref={country===c.source_tag?countryButton:null} className={`country-block ${country===c.source_tag?'tree-selected':''}`} aria-expanded={!closed.has(c.source_tag)} onClick={()=>{toggle(c.source_tag);onPage(page);onFilter(c.source_tag,'all');}}>{closed.has(c.source_tag)?<ChevronRight16Regular/>:<ChevronDown16Regular/>}<CountryIdentity tag={c.game_tag||c.source_tag} project={state?.project}/><small className="nav-count">{countryModels(c.source_tag).length}</small></button>
   {!closed.has(c.source_tag)&&<button className={`branch-block ${country===c.source_tag&&branch==='X'?'tree-selected':''}`} onClick={()=>onFilter(c.source_tag,'X')}><CodeName code="X" name={t('未分类')}/><small className="nav-count">{countryModels(c.source_tag).filter(m=>page==='preparation'?unclassified(m):!m.reality_role&&!modelFamily(m)?.reality_role).length}</small></button>}
   {!closed.has(c.source_tag)&&Object.entries(majorLabels).filter(([key])=>!review||key!=='X').map(([key,label])=>{const count=countryModels(c.source_tag).filter(m=>viewRows(m,view).some(row=>position?.(modelFamily(m),row).major_class===key)).length;return <button key={key} className={`branch-block ${country===c.source_tag&&branch===key?'tree-selected':''}`} onClick={()=>{onPage(page);onFilter(c.source_tag,key);}}><CodeName level="I" code={key} badge={marks?.get(key)} name={label}/><small className="nav-count">{count}</small></button>;})}
  </div>;

 return <aside className={`project-nav ${open?'expanded':'collapsed'}`}>
  <div className="sidebar-panels">
  <div className="nav-rail">{([['models',Box24Regular,t("模型管理")],['preparation',FolderArrowUp24Regular,t("批量导入")],['game',WindowApps24Regular,t('游戏界面配置')],['library',Link24Regular,t("装备定位")],['ordering',FolderOpen24Regular,t("宏观管理")],['build',Play24Regular,t("Mod 导出")]] as const).map(([key,Icon,label])=><Button key={key} appearance={page===key||(key==='preparation'&&page==='assets')||(key==='library'&&page==='reality')?'primary':'subtle'} icon={<Icon/>} data-mod-export={key==='build'||undefined} aria-label={label} title={label} onClick={()=>onPage(key==='preparation'&&page==='preparation'?'anotherBatch':key==='preparation'&&!state?'assets':key)}/>)}<Button className="rail-settings" appearance={page==='settings'?'primary':'subtle'} icon={<Settings24Regular/>} aria-label={t("设置")} title={t("设置")} onClick={()=>onPage('settings')}/></div>
  {page!=='models'&&page!=='preparation'&&<div className="nav-tree" inert={!open}><strong>{{game:t('游戏界面配置'),assets:t("批量导入"),preparation:t("批量导入"),library:t("装备定位"),reality:t("装备定位"),ordering:t("宏观管理"),build:t("Mod 导出"),settings:t("设置")}[page]}</strong>{page==='game'?<div id={'gi-nav-'+projectId}/> :page==='library'||page==='reality'?<>
    <div className="position-switch" role="group" aria-label={t("装备定位")}>
      <button type="button" aria-pressed={page==='reality'} title={t("现实定位")} onClick={()=>{if(page!=='reality')onPage('reality');}}>{t("现实定位")}</button>
      <button type="button" aria-pressed={page==='library'} title={t("游戏定位与链路")} onClick={()=>{if(page!=='library')onPage('library');}}>{t("游戏定位")}</button>
    </div>
    {state&&<div><PositionNavigation state={state} mode={page==='reality'?'reality':'game'} value={contextFilter} onChange={onContextFilter}/></div>}
  </>:page==='ordering'?<><button className={contextFilter!=='countries'?'tree-selected':''} onClick={()=>onContextFilter('classes')}>{t("军种分类")}</button><button className={contextFilter==='countries'?'tree-selected':''} onClick={()=>onContextFilter('countries')}>{t("国家管理")}</button></>:<p>{page==='assets'?t("提取模型和设计器图标及其依赖。"):page==='preparation'?t("扫描模型、整理依赖，确认后合并到主项目。"):page==='build'?t("选择原生或增强模式，检查并导出作品。"):t("外观、项目路径与游戏目录。")}</p>}</div>}
  {(page==='models'||page==='preparation')&&<div className="nav-tree" inert={!open}><strong className="nav-heading">{page==='preparation'?t("批量导入"):t("模型管理")}<button aria-label={t("全部国家与装备类别")} className={country==='all'&&branch==='all'?'tree-selected':''} onClick={()=>{onPage(page);onFilter('all','all');}}>{t('全部')}</button></strong>
    {(page==='models'||page==='preparation')&&<button data-unassigned className={branch==='X'&&country==='all'?'tree-selected':''} onClick={()=>onFilter('all','X')}><CodeName code="X" name={t("各国未分类汇总")}/><small className="nav-count">{unassigned}</small></button>}
    <button data-unmapped className={branch==='unmapped'&&country==='all'?'tree-selected':''} onClick={()=>onFilter('all','unmapped')}><span>{t('当前宿主未映射')}</span><small className="nav-count">{missing}</small></button>
    {generic?renderCountry(generic):page==='models'&&renderCountry({source_tag:'GEN',game_tag:'GEN',country_uid:'GEN'})}
    {usage&&fields.filter(k=>k!=='countries').map(renderAxis)}
    {usage&&<div className="sharing-countries" data-usage-axis="countries">{filters.countries}</div>}
    {countries.filter(c=>c.source_tag!=='GEN').map(renderCountry)}
  </div>}
  </div>
  {open&&<SidebarResize/>}
 </aside>;
}
