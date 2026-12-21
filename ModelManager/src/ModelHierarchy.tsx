import {t as uiText} from './i18n';
import {tentative,conflict} from './classificationReview';
import {batchIcons} from './preparationView';
import SpecialProjectMark from './SpecialProjectMark';
import {chain,projectRecords} from './TechnologyLinks';
import {Flag} from './CountrySharing';
import {mergedCard} from './GameBinding';
import {t,uiName,uiLanguage} from './i18n';
import CodeName from './CodeName';
import {useDisclosure} from './DisclosureSettings';
import {hostMarks} from './hostCatalog';
import {modelPositionResolver,type ModelView} from './modelPosition';
import {pendingByCountry} from './preparationView';
import {positionCatalogue} from './positionCatalog';
import { smallLabel } from './classification';
import { useLayoutEffect, useRef, useState } from 'react';
import { Badge, Button } from '@fluentui/react-components';
import { ChevronDown16Regular, ChevronRight16Regular, Add20Regular, Edit20Regular, Delete20Regular } from '@fluentui/react-icons';
import type { Row, Snapshot } from './api';

export const branchOf = (major: string) => major === 'S' ? 'sea' : ['A', 'H'].includes(major) ? 'air' : 'land';
export const branches = { land: '陆军', air: '空军', sea: '海军' };
const names: Record<string, string> = {
 'T/light':'轻型坦克','T/medium':'中型坦克','T/heavy':'重型坦克','T/modern':'现代坦克','T/amphibious':'两栖坦克',
 'A/carrier':'舰载飞机','A/light':'轻型飞机','A/medium':'中型飞机','A/heavy':'重型飞机','A/transport':'运输机',
 'S/submarine':'潜艇','S/destroyer':'驱逐舰','S/cruiser':'巡洋舰','S/battleship':'战列舰','S/carrier':'航空母舰',
 'V/apc':'装甲运兵车','V/ifv':'步兵战车','V/motorized':'摩托化车辆','V/recon':'侦察车辆',
 'I/infantry':'普通步兵','I/special':'特种步兵','I/marine':'海军陆战队',
 'H/attack':'攻击直升机','H/transport':'运输直升机','H/recon':'侦察直升机',
};
const order = Object.keys(names);
function roleName(route: Row | undefined, section: string) {
 if (!route) return '待配置定位';
 const role = String(route.role || route.probe_role || route.archetype || '');
 const labels: Record<string,string> = { MBT:'现代坦克', LT:'轻型坦克', MT:'中型坦克', HT:'重型坦克', APC:'装甲运兵车', IFV:'步兵战车' };
 const modern = section === 'T/modern' ? '现代' : '';
 if (/anti_air|SPAA|AA/i.test(role)) return modern + '自行防空';
 if (/destroyer|TD/i.test(role) && section.startsWith('T/')) return modern + '坦克歼击车';
 if (/artillery|SPG|SPART/i.test(role)) return modern + '自行火炮';
 return labels[role] || (section.startsWith('T/') && /tank_chassis/.test(role) ? names[section] : route.role || route.archetype || route.name || '待配置定位');
}
export default function ModelHierarchy({ editSeries,visitSource,users,usage,reveal,onPick,onImport,view='reality',snap, models, selected, onSelect, onEdit, onAdd, onFamilyDelete, country, major, search }: {
 editSeries?:(series:Row)=>void;visitSource?:(m:Row)=>void;users?:Map<string,Row[]>;usage?:boolean;reveal?:boolean;onPick?:(id:string,value:boolean)=>void;onImport?:(id:string)=>void;view?:ModelView;snap: Snapshot; models: Row[]; selected: string | null; onSelect: (id:string)=>void; onEdit:(row:Row)=>void; onAdd:(row:Row)=>void; onFamilyEdit:(row:Row)=>void; onFamilyDelete:(row:Row)=>void; country:string;major:string;search:string;
}) {
 const categories=positionCatalogue(snap.state,'reality');
 const majorOrder=categories.map(c=>c.code);
 const sectionOrder=new Map<string,number>();categories.forEach(c=>c.children.forEach((m:Row,i:number)=>{sectionOrder.set(c.code+'/'+m.key,i);sectionOrder.set(c.code+'/'+m.name,i);}));

 const projectMarks=new Map<string,Row[]>();
 const marks=hostMarks(snap.state,view==='game'),roleMarks=new Map<string,string>();
 const position=modelPositionResolver(snap.state,view),sectionNames=new Map<string,string>();

 const parent=(key:string)=>key.split('/').slice(0,key.split('/').length>2?-1:0).join('/') || 'root';
 const closed={has:(key:string)=>!disclosure.isOpen(key)};
 const toggle=(key:string)=>disclosure.toggle(key,parent(key));
 const families = new Map(snap.state.families.map(r => [r.family_uid,r]));
 const routes = new Map(snap.state.routes.map(r => [r.route_uid,r]));
 const countries = new Map(snap.state.countries.map(r => [r.country_uid,r]));
 const groups = new Map<string, Map<string, Map<string,Row[]>>>();
 const placed=(m:Row)=>!!(m.reality_role||families.get(m.family_uid)?.reality_role);
 const unmatched=models.filter(m=>!placed(m));
 function pendingSeries(items:Row[]){
 const drafts=new Map<string,Row[]>();
 for(const m of items){
   if(!drafts.has(m.family_uid))drafts.set(m.family_uid,[]);
   drafts.get(m.family_uid)!.push(m);
 }
 return groupSeries(drafts);
 }
 for (const model of models.filter(placed)) {
   const f = families.get(model.family_uid);
   const current=position(f,model),pending=!placed(model);
   const section=pending?'pending/pending':`${current.major_class}/${current.subrange}`;
   sectionNames.set(section,pending?'待分类':current.middleLabel);
   const route=routes.get(model.viewRoute||model.route_uid||f?.route_uid);
   const role = pending?'待指定定位':current.label || `${route?.archetype || '未映射'} ${smallLabel(f?.major_class,f?.subrange,f?.ui_role || roleName(route, section)).split(' ').slice(1).join(' ')}`;
   const badge=marks.get(model.viewRoute||model.route_uid);
   if(badge)roleMarks.set(section+'/'+role,badge);
   if(view==='game'&&route){
     const special=projectRecords(chain(snap.state,route));
     if(special?.length)projectMarks.set(section+'/'+role,special);
   }
   if (!groups.has(section)) groups.set(section,new Map());
   const roles = groups.get(section)!;
   if (!roles.has(role)) roles.set(role,new Map());
   const fs = roles.get(role)!;
   if (!fs.has(model.family_uid)) fs.set(model.family_uid,[]);
   const bucket=fs.get(model.family_uid)!;
   if(!bucket.some(x=>x.model_uid===model.model_uid))bucket.push(model);
 }
 // The search filter may hide the earliest member of a series.
 const familyYears=new Map<string,number>();
 const starts=new Map<string,number>();
 const keyOf=(tag:string,name:string)=>tag+':'+encodeURIComponent(name.toUpperCase().replace(/[ ‐‑‒–—−-]/g,''));
 const yearOf=(v:unknown)=>Number.isInteger(Number(v))&&Number(v)>0?Number(v):Infinity;
 for(const m of snap.state.models){
   if(m.deleted)continue;
   const f=families.get(m.family_uid);
   if(!f||f.deleted)continue;
   const r=m.registration_record;
   const member=[m.first_service_year,r?.UTT原年,r?.科技年,r?.装备年].map(yearOf).find(Number.isFinite)??Infinity;
   const y=yearOf(f.sort_year_override)<Infinity?yearOf(f.sort_year_override):Math.min(yearOf(f.first_service_year),member);
   familyYears.set(m.family_uid,Math.min(familyYears.get(m.family_uid)??Infinity,y));
   const tag=countries.get(f.country_uid)?.source_tag||m.recipient_tag||'GEN';
   const name=String(f.series_name||'').trim()||f.name_en||f.name_zh||t("未命名家族");
   const key=keyOf(tag,name)+'|'+(m.reality_role||f.reality_role);
   starts.set(key,Math.min(starts.get(key)??Infinity,y));
 }
 const familyYear=(id:string)=>familyYears.get(id)??yearOf(families.get(id)?.first_service_year);
 function groupSeries(fs:Map<string,Row[]>) {
   const groups=new Map<string,{name:string;tag:string;year:number;items:[string,Row[]][]}>();
   for(const [id,rows] of fs){
     const f=families.get(id);
     const name=String(f?.series_name||'').trim()||f?.name_en||f?.name_zh||t("未命名家族");
     const tag=countries.get(f?.country_uid)?.source_tag||rows[0]?.recipient_tag||'GEN';
     const k=keyOf(tag,name);
     const m=rows[0];
     const start=starts.get(k+'|'+(m?.reality_role||f?.reality_role));
     if(!groups.has(k))groups.set(k,{name,tag,year:Infinity,items:[]});
     const series=groups.get(k)!;
     series.year=Math.min(series.year,start??Infinity,familyYear(id));
     series.items.push([id,rows]);
   }
   for(const group of groups.values())group.items.sort(([a],[b])=>familyYear(a)-familyYear(b));
   return [...groups].sort(([ka,a],[kb,b])=>a.year-b.year||a.name.localeCompare(b.name,undefined,{numeric:true})||ka.localeCompare(kb));
 }
 // Open only this path on entry. Normal expansion and collapse remain user-controlled.
 const disclosure=useDisclosure(()=>{
   if(!reveal||!selected||search)return [];
   const model=models.find(m=>m.model_uid===selected);
   if(!model)return [];
   for(const [section,roles] of groups)for(const [role,fs] of roles){
     if(!fs.get(model.family_uid)?.some(m=>m.model_uid===selected))continue;
     const series=groupSeries(fs).find(([,s])=>s.items.some(([id])=>id===model.family_uid));
     if(!series)continue;
     const roleKey=section+'/'+role, seriesKey=roleKey+'/series:'+series[0];
     return [section,roleKey,seriesKey,seriesKey+'/'+model.family_uid].map(key=>({key,parent:parent(key)}));
   }
   return [];
 });
 const list=useRef<HTMLDivElement>(null);
 useLayoutEffect(()=>{
   if(!reveal)return;
   const frame=requestAnimationFrame(()=>list.current?.querySelector('.unit-selected')?.scrollIntoView({block:'center',inline:'nearest'}));
   return ()=>cancelAnimationFrame(frame);
 },[]);
 const occupied = new Set(snap.state.models.filter(m=>!m.deleted).map(m=>m.family_uid));
 for(const f of snap.state.families) {
   if(usage||major==='X'||major==='unmapped'||!f.reality_role || f.deleted || occupied.has(f.family_uid) || (country!=='all'&&countries.get(f.country_uid)?.source_tag!==country) || (major!=='all'&&position(f).major_class!==major) || (search&&!`${f.name_en} ${f.name_zh}`.toLowerCase().includes(search.toLowerCase())))continue;
   const current=position(f),section=`${current.major_class}/${current.subrange}`, role=current.label||smallLabel(current.major_class,current.subrange,f.ui_role || '');sectionNames.set(section,current.middleLabel);
   if(!groups.has(section))groups.set(section,new Map());
   if(!groups.get(section)!.has(role))groups.get(section)!.set(role,new Map());
   groups.get(section)!.get(role)!.set(f.family_uid,[]);
 }
 const activeShared=new Set(snap.state.deployments.filter(d=>d.game_tag==='GEN' && d.enabled!==false && !d.deleted).map(d=>d.model_uid));
 const isModelActive=(m:Row)=>!m.deleted && !m.host_unmapped && (m.registration_record?.类别==='海军通用池'?activeShared.has(m.model_uid):m.enabled);
 const linkedIcons=new Set(snap.state.icons.filter(i=>i.enabled!==false&&i.resource_uid).map(i=>i.model_uid));
 const familyIcons=new Set(snap.state.icons.filter(i=>i.enabled!==false&&i.resource_uid&&!i.model_uid).map(i=>i.family_uid));
 const appearanceIcons=new Set(snap.state.appearances.filter(a=>a.icon_resource_uid).map(a=>a.appearance_uid));
 const pending=(m:Row)=>!m.deleted&&(onPick?!batchIcons(m).length:
   !!(m.registration_record||m.source_recipe)&&!linkedIcons.has(m.model_uid)&&!familyIcons.has(m.family_uid)&&!appearanceIcons.has(m.appearance_uid)&&
   !m.cross_rules?.some((r:Row)=>r.enabled!==false&&(r.icon||r.native_icons)));
 const disabled=(m:Row)=>!m.deleted&&(onPick?m.source_inventory?.status!=='resolved':!isModelActive(m));
 const dots=(items:Row[])=>{
   const gray=items.some(pending),red=items.some(disabled);
   return <>{items.some(tentative)&&<span style={{color:'#d79727'}} role="img" title={t('暂定分类')} aria-label={t('暂定分类')}> ◆</span>}
     {items.some(conflict)&&<span style={{color:'#d54848'}} role="img" title={t('分类冲突')} aria-label={t('分类冲突')}> !</span>}
     {gray&&<span className="pending-icon-dot" role="img" aria-label={t('图标待确认')} title={t('图标待确认')}/>}
     {red&&<span className="pending-icon-dot disabled-model-dot" role="img" aria-label={t('模型未启用')} title={t('模型未启用')}/>}</>;
 };
 const chevron = (key:string) => closed.has(key) ? <ChevronRight16Regular/> : <ChevronDown16Regular/>;
 function foreignUses(m:Row){
    const home=countries.get(families.get(m.family_uid)?.country_uid);
    return (users?.get(m.model_uid)||[]).filter(d=>d.game_tag!=='GEN'&&d.game_tag!==home?.source_tag&&d.game_tag!==home?.game_tag);
 }
 function usageTags(m:Row){
    return <span className="use-tags">{foreignUses(m).map(d=><Flag key={d.binding_uid} tag={d.game_tag} project={snap.state.project}/>)}</span>;
 }
 function usageLabel(m:Row,language=uiLanguage()){
    if(!usage||country==='all')return '';
    const c=users?.get(m.model_uid)?.find(d=>d.game_tag===country)?.game_card;
    const card=mergedCard(m.game_card,c);
    return card.key||card[language]||'';
 }
 function modelProjects(m:Row){
   if(m.source_inventory?.special_projects?.length)return m.source_inventory.special_projects;
   const route=routes.get(m.viewRoute||m.route_uid||families.get(m.family_uid)?.route_uid);
   if(!route)return [];
   const item=chain(snap.state,route);
   const records=projectRecords(item);
   const host=snap.state.project.model_import?.host_kind||'vanilla';
   const pin=m.tech_choices?.[host]?.[route.archetype];
   const eq=pin?.split('/')[1]||m.registration_record?.具体装备||m.registration_record?.UTT原装备;
   return eq?records.filter(p=>p.equipment===eq&&(!pin||!p.viaTech||p.project===pin.split('/')[0])):item.tiers?.length?[]:records;
 }
 function origin(m:Row){
    const tag=countries.get(families.get(m.family_uid)?.country_uid)?.source_tag||'GEN';
    const imported=usage&&foreignUses(m).some(d=>country==='all'||d.game_tag===country);
    return imported&&tag!=='GEN'?<button type="button" className="source-link" title={uiText("转到源型号")} onKeyDown={e=>e.stopPropagation()} onClick={e=>{e.stopPropagation();visitSource?.(m)}}>{uiText("来源")} <Flag tag={tag} project={snap.state.project}/></button>:null;
 }
 return <div ref={list} className="hierarchy" data-model-list={onPick?undefined:""} role="region" aria-label={t("分级模型列表")}>
   <div className="unit-grid column-labels"><span>{onPick?t("选择"):t("编号")}</span><span>{t("单位名称")}</span>{users&&<span>{uiText("使用国家")}</span>}<span>{t("作者")}</span><span>{onPick?t('操作'):t("状态")}</span></div>
   {[...groups].sort(([a],[b])=>(majorOrder.indexOf(a.split('/')[0])-majorOrder.indexOf(b.split('/')[0]))||((sectionOrder.get(a)??999)-(sectionOrder.get(b)??999))).map(([section,roles]) => <section className="category-section" key={section}>
     <button className="category-heading" aria-expanded={!!(onPick&&search)||!closed.has(section)} onClick={()=>toggle(section)}>{chevron(section)}<strong><CodeName level="II" badge={marks.get(section)} text={sectionNames.get(section)||section} trailing={dots([...roles.values()].flatMap(fs=>[...fs.values()].flat()))}/></strong><span title={t("家族数 / 单位总数")} aria-label={t("家族数 / 单位总数")}>{new Set([...roles.values()].flatMap(fs=>[...fs.keys()])).size} / {new Set([...roles.values()].flatMap(fs=>[...fs.values()].flat().map(m=>m.model_uid))).size}</span></button>
     {(!closed.has(section)||!!(search&&(onPick||snap.state.project.registration_review))) && [...roles].map(([role,fs]) => { const roleKey=section+'/'+role; return <div className="role-group" key={roleKey}>
       <button className="role-heading" aria-expanded={!!(onPick&&search)||!closed.has(roleKey)} onClick={()=>toggle(roleKey)}>{chevron(roleKey)}<strong><CodeName level="III" badge={roleMarks.get(roleKey)} text={role} trailing={<><SpecialProjectMark category records={projectMarks.get(roleKey)}/>{dots([...fs.values()].flat())}</>}/></strong><small>{fs.size}{" "}{t("个家族")}</small></button>
       {(!closed.has(roleKey)||!!(search&&(onPick||snap.state.project.registration_review))) && groupSeries(fs).map(([seriesId,series])=>{
         const seriesKey=roleKey+'/series:'+seriesId;
         const expanded=search?!disclosure.isOpen(seriesKey+'/search'):!closed.has(seriesKey);
         return <section className="series-group" key={seriesKey}>
           <div style={{display:"flex",alignItems:"center"}}><button style={{flex:1,minWidth:0}} className="role-heading series-heading" data-series-year={Number.isFinite(series.year)?series.year:undefined} aria-expanded={expanded} onClick={()=>search?disclosure.toggle(seriesKey+'/search',seriesKey):toggle(seriesKey)}>
             {expanded?<ChevronDown16Regular/>:<ChevronRight16Regular/>}<strong><CodeName level="IV" name={series.name+' '+t('系列')}/>{dots(series.items.flatMap(([,members])=>members))}</strong>
             <small>{Number.isFinite(series.year)?series.year+' · ':''}{series.items.length} {t('个家族')}</small>
           </button>
           {!usage&&editSeries&&<Button data-edit-series appearance="subtle" icon={<Edit20Regular/>} aria-label={uiText("编辑系列名称")} title={uiText("编辑系列名称")} onClick={()=>editSeries(series)}/>}</div>
           {expanded&&series.items.map(([id,rows]) => { const key=seriesKey+'/'+id; const show=search?!disclosure.isOpen(key+'/search'):!closed.has(key); const family=families.get(id); const active=rows.some(r=>r.model_uid===selected); return <div key={key} className={`family-group ${active?'family-active':''}`}>
         <div className="family-header"><button className="family-heading" aria-expanded={show} onClick={()=>search?disclosure.toggle(key+'/search',key):toggle(key)}>{show?<ChevronDown16Regular/>:<ChevronRight16Regular/>}<strong><CodeName level="V" name={family?.series_family_label?.trim()||uiName(family)||t("未命名家族")}/>{dots(rows)}</strong><small>{family?.first_service_year || ''} · {rows.length}{" "}{t("个单位")}</small></button>{!usage&&<><Button appearance="subtle" icon={<Add20Regular/>} aria-label={t("添加家族型号")} onClick={()=>onAdd(family!)}/><Button appearance="subtle" icon={<Delete20Regular/>} aria-label={t("删除家族")} onClick={()=>onFamilyDelete(family!)}/></>}</div>
         {show && [...rows].sort((a,b)=>Number(b.is_base)-Number(a.is_base)).map(model=><div key={model.model_uid} data-row-uid={model.model_uid} className={`unit-grid unit-row ${selected===model.model_uid?'unit-selected':''}`} tabIndex={0} onClick={()=>{onSelect(model.model_uid);onEdit(model);}} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(model.model_uid);onEdit(model);}}}>
           {onPick?<input className="import-check" type="checkbox" aria-label={t('选择型号')+' '+uiName(model)} checked={!!model.import_selected} onKeyDown={e=>e.stopPropagation()} onClick={e=>e.stopPropagation()} onChange={e=>onPick(model.model_uid,e.target.checked)}/>:<strong>{snap.numbers[model.model_uid] || (model.source_inventory?.plugin_card&&model.enabled?model.technical_ident:'') || t("草稿")}</strong>}<span><strong>{usageLabel(model)|| uiName(model) || t("未命名")}<SpecialProjectMark records={modelProjects(model)}/>{dots([model])}</strong>{origin(model)}{uiLanguage()==='zh' && (usageLabel(model)||model.name_zh)!==(usageLabel(model,'en')||model.name_en) && <small>{usageLabel(model,'en')||model.name_en}</small>}{snap.visual_preview?.[model.model_uid]?.map((item,i)=><small key={i} title={item}> · {item}</small>)}</span>{users&&usageTags(model)}<span>{model.author || '—'}{onPick&&!model.route_uid&&view!=='game'&&<small>{t('当前宿主未映射')}</small>}{view==='game'&&<small>{(model.route_uids||[]).map((id:string)=>routes.get(id)?.archetype).filter(Boolean).join(' / ')||t('当前宿主未映射')}</small>}</span>{onImport?<Button size="small" onKeyDown={e=>e.stopPropagation()} onClick={e=>{e.stopPropagation();onImport(model.model_uid);}}>{t('加入项目')}</Button>:<Badge appearance="tint" color={model.deleted?'danger':isModelActive(model)?'success':'subtle'}>{model.deleted?t("已删除"):model.host_unmapped?t('当前宿主未映射'):isModelActive(model)?t("生效"):t("待确认")}</Badge>}
         </div>)}
       </div>;})}
       </section>;})}
     </div>;})}
   </section>)}
   {pendingByCountry(unmatched,families,countries).map(([tag,items])=><section key={tag} data-pending-country={tag}><div className="category-heading"><CodeName code="X" name={tag+' · '+t("未分类")+' · '+items.length} trailing={dots(items)}/></div>{
     pendingSeries(items).map(([id,series])=><section className="series-group" key={id}>
      {series.items.some(([fid])=>families.get(fid)?.series_name)&&<div className="role-heading series-heading">
       <strong><CodeName level="IV" name={series.name+' '+t('系列')}/></strong>
       {!usage&&editSeries&&<Button data-edit-series appearance="subtle" icon={<Edit20Regular/>} aria-label={uiText("编辑系列名称")} title={uiText("编辑系列名称")} onClick={()=>editSeries(series)}/>}
      </div>}
      {series.items.flatMap(([,rows])=>rows).map(model=><div key={model.model_uid} data-row-uid={model.model_uid} className={`unit-grid unit-row ${selected===model.model_uid?'unit-selected':''}`} tabIndex={0} onClick={()=>{onSelect(model.model_uid);onEdit(model);}} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(model.model_uid);onEdit(model);}}}><strong>{snap.numbers[model.model_uid]||t("草稿")}</strong><span><strong>{uiName(model)}{dots([model])}</strong></span>{users&&usageTags(model)}<span>{model.author||'—'}</span><Badge appearance="tint">{t("待定位")}</Badge></div>)}</section>)}</section>)}
   {snap.visual_preview?._error && <div role="alert">{t("视觉等级预览失败")} · {snap.visual_preview._error.join(' ')}</div>}
   {!groups.size && !unmatched.length && <div className="empty">{t("没有符合条件的单位。")}</div>}
 </div>;
}
