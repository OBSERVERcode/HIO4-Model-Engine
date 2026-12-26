import {t as uiText} from './i18n';
import {ModelLegend,modelMarks} from './ModelLegend';
import SpecialProjectMark from './SpecialProjectMark';
import {chain,projectRecords} from './TechnologyLinks';
import {Flag} from './CountrySharing';
import {mergedCard} from './GameBinding';
import {t,uiName,uiLanguage,translate} from './i18n';
import {names,type Languages} from './GalleryCards';
import {gamePositionName,gamePositions} from './gamePositions';
import {realityRoleLabel,realityRolesFor} from './realityRoles';
import CodeName from './CodeName';
import ModelGallery,{type GalleryGroup,type GalleryData} from './ModelGallery';
import {modelFlagYear} from './flagYears';
import {DisclosureContext,useDisclosure} from './DisclosureSettings';
import {modelPositionResolver,type ModelView} from './modelPosition';
import {pendingByCountry} from './preparationView';
import { useContext, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { Badge, Button } from '@fluentui/react-components';
import { ChevronDown16Regular, ChevronRight16Regular, Add20Regular, Edit20Regular, Delete20Regular } from '@fluentui/react-icons';
import type { Row, Snapshot } from './api';

export const branchOf = (major: string) => major === 'S' ? 'sea' : ['A', 'H'].includes(major) ? 'air' : 'land';
export const branches = { land: '陆军', air: '空军', sea: '海军' };
export default function ModelHierarchy({ grid=false,renderGallery,addExisting,fillAuthor,editSeries,visitSource,users,usage,reveal,pickGroup,onPick,onImport,view='reality',snap, models, selected, onSelect, onEdit, onAdd, onFamilyDelete, country, major, search }: {
 renderGallery?:(data:GalleryData)=>React.ReactNode;grid?:boolean;addExisting?:(family:Row)=>void;fillAuthor?:(ids:string[])=>void;editSeries?:(series:Row)=>void;visitSource?:(m:Row)=>void;users?:Map<string,Row[]>;usage?:boolean;reveal?:boolean;pickGroup?:(rows:Row[],checked:boolean)=>void;onPick?:(id:string,value:boolean)=>void;onImport?:(id:string)=>void;view?:ModelView;snap: Snapshot; models: Row[]; selected: string | null; onSelect: (id:string)=>void; onEdit:(row:Row)=>void; onAdd:(row:Row)=>void; onFamilyEdit:(row:Row)=>void; onFamilyDelete:(row:Row)=>void; country:string;major:string;search:string;
}) {
 const position=useMemo(()=>modelPositionResolver(snap.state,view),[snap.state,view]);
 const {categories,marks}=position;
 const unsigned=fillAuthor?models.filter(m=>!m.author?.trim()).map(m=>m.model_uid):[];
 const majorOrder=categories.map(c=>c.code);
 const sectionOrder=new Map<string,number>();categories.forEach(c=>c.children.forEach((m:Row,i:number)=>{sectionOrder.set(c.code+'/'+m.key,i);sectionOrder.set(c.code+'/'+m.name,i);}));

 const projectMarks=new Map<string,Row[]>();
 const roleMarks=new Map<string,string>(),sectionNames=new Map<string,string>();

 const parents=new Map<string,string>();
 const parent=(key:string)=>parents.get(key)||key.slice(0,key.lastIndexOf('/'))||'root';
 const closed={has:(key:string)=>!disclosure.isOpen(key)};
 const toggle=(key:string)=>disclosure.toggle(key,parent(key));
 const families = useMemo(()=>new Map(snap.state.families.map(r => [r.family_uid,r])),[snap.state]);
 const placements=useMemo(()=>new Map(snap.state.models.map(m=>[m.model_uid,position(families.get(m.family_uid),m)])),[snap.state,position,families]);
 const placement=(m:Row)=>placements.get(m.model_uid)!;
 const countries = new Map(snap.state.countries.map(r => [r.country_uid,r]));
 const groups = new Map<string, Map<string, Map<string,Row[]>>>();
 const placed=(m:Row)=>!placement(m).unclassified;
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
   const current=placement(model),route=current.route;
   const section=current.major_class+'/'+current.subrange;
   sectionNames.set(section,current.middleLabel);
   const role=current.label;
   const badge=marks.get(route?.route_uid);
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
 const siblings=new Map<string,Set<string>>();
 const groupKey=(key:string,m:Row|undefined,f?:Row)=>{
   const x=m?placement(m):position(f);
   return JSON.stringify([key,...(x.unclassified?['X']:[x.major_class,x.subrange,x.label])]);
 };
 const familyYears=new Map<string,number>();
 const starts=new Map<string,number>();
 const keyOf=(tag:string,name:string)=>tag+':'+encodeURIComponent(name.toUpperCase().replace(/[\s‐‑‒–—−-]/g,''));
 const yearOf=(v:unknown)=>Number.isInteger(Number(v))&&Number(v)>0?Number(v):Infinity;
 for(const m of snap.state.models){
   if(m.deleted)continue;
   const f=families.get(m.family_uid)||m.pending_family;
   if(!f||f.deleted)continue;
   const r=m.registration_record;
   const member=[m.first_service_year,r?.UTT原年,r?.科技年,r?.装备年].map(yearOf).find(Number.isFinite)??Infinity;
   const y=yearOf(f.sort_year_override)<Infinity?yearOf(f.sort_year_override):Math.min(yearOf(f.first_service_year),member);
   familyYears.set(m.family_uid,Math.min(familyYears.get(m.family_uid)??Infinity,y));
   const tag=countries.get(f.country_uid)?.source_tag||m.recipient_tag||'GEN';
   const name=String(f.series_name||'').trim()||f.name_en||f.name_zh||t("未命名家族");
   const key=groupKey(keyOf(tag,name),m);
   if(!siblings.has(key))siblings.set(key,new Set());
   siblings.get(key)!.add(m.family_uid);
   starts.set(key,Math.min(starts.get(key)??Infinity,y));
 }
 // Empty registered families also contribute a V node.
 const occupied=new Set(snap.state.models.filter(m=>!m.deleted).map(m=>m.family_uid));
 for(const f of snap.state.families){
   if(f.deleted||occupied.has(f.family_uid)||position(f).unclassified)continue;
   const tag=countries.get(f.country_uid)?.source_tag||'GEN';
   const name=String(f.series_name||'').trim()||f.name_en||f.name_zh||t("未命名家族");
   const k=groupKey(keyOf(tag,name),undefined,f);
   if(!siblings.has(k))siblings.set(k,new Set());
   siblings.get(k)!.add(f.family_uid);
 }
 const familyYear=(id:string)=>familyYears.get(id)??yearOf(families.get(id)?.first_service_year);
 function groupSeries(fs:Map<string,Row[]>) {
   const groups=new Map<string,{name:string;tag:string;year:number;multi:boolean;items:[string,Row[]][]}>();
   for(const [id,rows] of fs){
     const f=families.get(id)||rows[0]?.pending_family;
     const name=String(f?.series_name||'').trim()||f?.name_en||f?.name_zh||t("未命名家族");
     const tag=countries.get(f?.country_uid)?.source_tag||rows[0]?.recipient_tag||'GEN';
     const k=keyOf(tag,name);
     const m=rows[0];
     const key=groupKey(k,m,f),start=starts.get(key);
     if(!groups.has(k))groups.set(k,{name,tag,multi:(siblings.get(key)?.size||0)>1,year:Infinity,items:[]});
     const series=groups.get(k)!;
     series.year=Math.min(series.year,start??Infinity,familyYear(id));
     series.items.push([id,rows]);
   }
   for(const group of groups.values())group.items.sort(([a],[b])=>familyYear(a)-familyYear(b));
   return [...groups].sort(([ka,a],[kb,b])=>a.year-b.year||a.name.localeCompare(b.name,undefined,{numeric:true})||ka.localeCompare(kb));
 }
 // Open only this path on entry. Normal expansion and collapse remain user-controlled.
 function pathTo(id:string|null){
   const model=models.find(m=>m.model_uid===id);
   if(!model)return [];
   for(const [section,roles] of groups)for(const [role,fs] of roles){
     if(!fs.get(model.family_uid)?.some(m=>m.model_uid===id))continue;
     const series=groupSeries(fs).find(([,s])=>s.items.some(([fid])=>fid===model.family_uid));
     if(!series)continue;
     const roleKey=section+'/'+role,seriesKey=roleKey+'/series:'+series[0];
     return [section,roleKey,seriesKey,seriesKey+'/'+model.family_uid].map(key=>({key,parent:parent(key)}));
   }
   return [];
 }
 for(const [section,roles] of groups){
   parents.set(section,'root');
   for(const role of roles.keys())parents.set(section+'/'+role,section);
 }
 const {single,multiRoles}=useContext(DisclosureContext);
 // Only III is a selection. IV and V are independent disclosures, even under a single role.
 const disclosure=useDisclosure(()=>reveal?pathTo(selected):[],parent=>
   parent==='root'?single:groups.has(parent)?(onPick?single:!multiRoles):false);
 const list=useRef<HTMLDivElement>(null);
 useLayoutEffect(()=>{
   if(!reveal&&!selected)return;
   const frame=requestAnimationFrame(()=>list.current?.querySelector('.unit-selected')?.scrollIntoView({block:'center',inline:'nearest'}));
   return ()=>cancelAnimationFrame(frame);
 },[grid]);
 for(const f of snap.state.families) {
   if(usage||major==='X'||major==='unmapped'||position(f).unclassified || f.deleted || occupied.has(f.family_uid) || (country!=='all'&&countries.get(f.country_uid)?.source_tag!==country) || (major!=='all'&&position(f).major_class!==major) || (search&&!`${f.name_en} ${f.name_zh}`.toLowerCase().includes(search.toLowerCase())))continue;
   const current=position(f),section=`${current.major_class}/${current.subrange}`, role=current.label;sectionNames.set(section,current.middleLabel);
   if(!groups.has(section))groups.set(section,new Map());
   if(!groups.get(section)!.has(role))groups.get(section)!.set(role,new Map());
   groups.get(section)!.get(role)!.set(f.family_uid,[]);
   parents.set(section,'root');parents.set(section+'/'+role,section);
 }
 const activeShared=new Set(snap.state.deployments.filter(d=>d.game_tag==='GEN' && d.enabled!==false && !d.deleted).map(d=>d.model_uid));
 const isModelActive=(m:Row)=>!m.deleted && !m.host_unmapped && (m.registration_record?.类别==='海军通用池'?activeShared.has(m.model_uid):m.enabled);
 const linkedIcons=new Set(snap.state.icons.filter(i=>i.enabled!==false&&i.resource_uid).map(i=>i.model_uid));
 const familyIcons=new Set(snap.state.icons.filter(i=>i.enabled!==false&&i.resource_uid&&!i.model_uid).map(i=>i.family_uid));
 const appearanceIcons=new Set(snap.state.appearances.filter(a=>a.icon_resource_uid).map(a=>a.appearance_uid));
 const projectChecks=onPick?undefined:{
   pending:(m:Row)=>!m.deleted&&!!(m.registration_record||m.source_recipe)&&
     !m.side_icon_png&&!m.high_icon_png&&!linkedIcons.has(m.model_uid)&&!familyIcons.has(m.family_uid)&&!appearanceIcons.has(m.appearance_uid)&&
     !m.cross_rules?.some((r:Row)=>r.enabled!==false&&(r.icon||r.native_icons)),
   inactive:(m:Row)=>!m.deleted&&!isModelActive(m)
 };
 const dots=(items:Row[])=>modelMarks(items,projectChecks);
 const chevron = (key:string) => closed.has(key) ? <ChevronRight16Regular/> : <ChevronDown16Regular/>;
 function foreignUses(m:Row){
    const home=countries.get(families.get(m.family_uid)?.country_uid);
    return (users?.get(m.model_uid)||[]).filter(d=>d.game_tag!=='GEN'&&d.game_tag!==home?.source_tag&&d.game_tag!==home?.game_tag);
 }
 function usageTags(m:Row){
    return <span className="use-tags">{foreignUses(m).map(d=><Flag key={d.binding_uid} tag={d.game_tag} project={snap.state.project} year={modelFlagYear(m,families.get(m.family_uid))}/>)}</span>;
 }
 function usageLabel(m:Row,language=uiLanguage()){
    if(!usage||country==='all')return '';
    const c=users?.get(m.model_uid)?.find(d=>d.game_tag===country)?.game_card;
    const card=mergedCard(m.game_card,c);
    return card.key||card[language]||'';
 }
 function modelProjects(m:Row){
   if(m.source_inventory?.special_projects?.length)return m.source_inventory.special_projects;
   const route=placement(m).route;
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
    return imported&&tag!=='GEN'?<button type="button" className="source-link" title={uiText("转到源型号")} onKeyDown={e=>e.stopPropagation()} onClick={e=>{e.stopPropagation();visitSource?.(m)}}>{uiText("来源")} <Flag tag={tag} project={snap.state.project} year={modelFlagYear(m,families.get(m.family_uid))}/></button>:null;
 }
 const groupCheck=(rows:Row[],label:string)=>{
   if(!pickGroup||!rows.length)return null;
   const count=rows.filter(m=>m.import_selected).length;
   return <input type="checkbox" className="import-check pick-group" aria-label={t('选择')+' '+label}
     ref={el=>{if(el)el.indeterminate=count>0&&count<rows.length;}} checked={count===rows.length}
     onChange={e=>pickGroup(rows,e.target.checked)}/>;
 };
 const seriesEdit=(series:Row)=>!usage&&editSeries&&<Button data-edit-series appearance="subtle" icon={<Edit20Regular/>} aria-label={uiText("编辑系列名称")} title={uiText("编辑系列名称")} onClick={()=>editSeries(series)}/>;
 const sections=[...groups].sort(([a],[b])=>(majorOrder.indexOf(a.split('/')[0])-majorOrder.indexOf(b.split('/')[0]))||((sectionOrder.get(a)??999)-(sectionOrder.get(b)??999)));
 const roleTitle=(roleKey:string,role:string,rows:Row[])=><CodeName level="III" badge={roleMarks.get(roleKey)} text={role} trailing={<><SpecialProjectMark category records={projectMarks.get(roleKey)}/>{dots(rows)}</>}/>;

 // Only the content beneath the shared II/III controls changes with the layout.
 const catalogue=useMemo(()=>{
   const result=new Map<string,Map<string,Row>>();
   for(const r of view==='game'?gamePositions(snap.state):realityRolesFor(snap.state)){
     const game=view==='game';
     const key=game?(r.major_class||'X')+'/'+(r.subrange||'pending'):r.major+'/'+(r.group||r.subrange||'pending');
     const label=[game?r.code||r.archetype:r.code,game?gamePositionName(r):realityRoleLabel(r)].filter(Boolean).join(' ');
     if(!result.has(key))result.set(key,new Map());
     result.get(key)!.set(label,r);
   }
   return result;
 },[view,snap.state]);
 useLayoutEffect(()=>{
   if(onPick||renderGallery)return;
   // Preserve open paths when switching layouts. Seed the gallery when there is no open role.
   const open=sections.some(([section,roles])=>disclosure.isOpen(section)&&[...roles].some(([name,fs])=>
     (!multiRoles||disclosure.isOpen(section+'/'+name))&&[...fs.values()].some(rows=>rows.length)));
   if(!grid){
     const path=pathTo(selected);
     if(path.length&&open&&path.slice(0,2).every(p=>disclosure.isOpen(p.key)))
       disclosure.setOpened(old=>[...old.filter(x=>!path.some(y=>y.key===x.key)),...path]);
     return;
   }
   if(open&&(!search||!multiRoles))return;
   const all=sections.flatMap(([section,roles])=>[...roles].filter(([,fs])=>[...fs.values()].some(rows=>rows.length))
     .map(([name])=>section+'/'+name));
   const first=pathTo(selected)[1]?.key||all[0];
   const bySection=new Map<string,string>();
   for(const key of all)if(key===first||!bySection.has(parent(key)))bySection.set(parent(key),key);
   const keys=single?(first?[first]:[]):multiRoles?all:[...bySection.values()];
   disclosure.setOpened([...new Set(keys.flatMap(k=>[parent(k),k]))].map(key=>({key,parent:parent(key)})));
 },[grid,search,view]);
 function sectionLayout(showTiles?:(group:GalleryGroup)=>React.ReactNode,tiles?:Map<string,GalleryGroup>,language?:Languages){
   return sections.map(([section,roles])=>{
     const all=[...roles.values()].flatMap(fs=>[...fs.values()].flat());
     const count=new Set(all.map(m=>m.model_uid)).size;
     const results=!!(search&&snap.state.project.registration_review);
     const visible=(key:string)=>results?!disclosure.isOpen(key+'/results'):disclosure.isOpen(key);
     const switchGroup=(key:string)=>results?disclosure.toggle(key+'/results',key):toggle(key);
     const expanded=visible(section)||!!(search&&onPick);
     const known=catalogue.get(section);
     const labels=[...new Set([...(known?.keys()||[]),...roles.keys()])];
     const populated=[...roles].filter(([,fs])=>[...fs.values()].some(rows=>rows.length));
     const opened=populated.filter(([name])=>multiRoles?visible(section+'/'+name):disclosure.isOpen(section+'/'+name));
     if(!multiRoles&&!onPick&&!opened.length){
       const first=labels.find(name=>populated.some(([role])=>role===name));
       if(first)opened.push([first,roles.get(first)!]);
     }
     return <section className={onPick?'category-section':'category-section role-section'} data-position-section={section} key={section}>
       {groupCheck(all,sectionNames.get(section)||section)}
       <button className="category-heading" aria-expanded={expanded} onClick={()=>switchGroup(section)}>
         {expanded?<ChevronDown16Regular/>:<ChevronRight16Regular/>}<strong><CodeName level="II" badge={marks.get(section)} text={sectionNames.get(section)||section} trailing={dots(all)}/></strong>
         {!onPick&&<i className="gallery-rule"/>}
         <span title={t("家族数 / 单位总数")} aria-label={t("家族数 / 单位总数")}>{new Set([...roles.values()].flatMap(fs=>[...fs.keys()])).size} / {count}</span>
       </button>
       {expanded&&!onPick&&<div className="role-group role-strip" role="group" aria-label={sectionNames.get(section)||section}>
         {labels.map(name=>{
           const key=section+'/'+name,items=[...(roles.get(name)?.values()||[])].flat();
           const r=known?.get(name),tile=tiles?.get(key),zh=r?.name||r?.role||'';
           const [main,sub]=language?names(tile||{zh,en:r?.en||translate(zh,'en')},language):[];
           const open=opened.some(([label])=>label===name);
           return <button key={key} className="role-heading" title={[name,sub,items.length].filter(x=>x!==undefined&&x!=='').join(' · ')} disabled={!items.length} aria-pressed={open}
             onClick={()=>{if(multiRoles)switchGroup(key);else if(!open)disclosure.toggle(key,section);}}>
             <CodeName level="III" text={name} code={r?.code||r?.archetype||'—'} name={r?(view==='game'?gamePositionName(r):realityRoleLabel(r)):undefined} badge={roleMarks.get(key)}
               caption={language&&(tile||r)?<span className="gallery-caption">{main}{sub&&<small lang="en">{sub}</small>}</span>:undefined}
               trailing={<><SpecialProjectMark category records={projectMarks.get(key)}/>{dots(items)}</>}/>
             <small>{items.length}</small>
           </button>;
         })}
       </div>}
       {expanded&&(onPick?[...roles]:opened).map(([role,fs])=>{
         const roleKey=section+'/'+role,tile=tiles?.get(roleKey);
         return <div className="role-group" key={roleKey}>
           {onPick&&<>{groupCheck([...fs.values()].flat(),role)}<button className="role-heading" aria-expanded={!!search||!closed.has(roleKey)} onClick={()=>toggle(roleKey)}>{chevron(roleKey)}<strong>{roleTitle(roleKey,role,[...fs.values()].flat())}</strong><small>{fs.size}{" "}{uiLanguage()==='en'&&fs.size===1?'family':t("个家族")}</small></button></>}
           {!onPick&&opened.length>1&&<strong className="open-role-title">{roleTitle(roleKey,role,[...fs.values()].flat())}</strong>}
           {showTiles?(tile&&showTiles(tile)):(!onPick||!closed.has(roleKey)||!!search)&&<>
       {groupSeries(fs).map(([seriesId,series])=>{
         const seriesKey=roleKey+'/series:'+seriesId;
         const expanded=search?!disclosure.isOpen(seriesKey+'/search'):!closed.has(seriesKey);
         return <section className="series-group" data-flat={!series.multi} key={seriesKey}>
           {series.multi&&<div style={{display:"flex",alignItems:"center"}}>{groupCheck(series.items.flatMap(([,rows])=>rows),series.name)}<button style={{flex:1,minWidth:0}} className="role-heading series-heading" data-series-year={Number.isFinite(series.year)?series.year:undefined} aria-expanded={expanded} onClick={()=>search?disclosure.toggle(seriesKey+'/search',seriesKey):toggle(seriesKey)}>
             {expanded?<ChevronDown16Regular/>:<ChevronRight16Regular/>}<strong><CodeName level="IV" name={series.name+' '+t('系列')}/>{dots(series.items.flatMap(([,members])=>members))}</strong>
             <small>{Number.isFinite(series.year)?series.year+' · ':''}{series.items.length} {uiLanguage()==='en'&&series.items.length===1?'family':t('个家族')}</small>
           </button>
           {seriesEdit(series)}</div>}
           {(!series.multi||expanded)&&series.items.map(([id,rows]) => { const key=seriesKey+'/'+id; const show=search?!disclosure.isOpen(key+'/search'):!closed.has(key); const family=families.get(id); const active=rows.some(r=>r.model_uid===selected); return <div key={key} className={`family-group ${active?'family-active':''}`}>
         <div className="family-header">{groupCheck(rows,uiName(family))}<button className="family-heading" aria-expanded={show} onClick={()=>search?disclosure.toggle(key+'/search',key):toggle(key)}>{show?<ChevronDown16Regular/>:<ChevronRight16Regular/>}<strong><CodeName level="V" name={family?.series_family_label?.trim()||uiName(family)||t("未命名家族")}/>{dots(rows)}</strong><small>{family?.first_service_year?family.first_service_year+' · ':''}{rows.length}{" "}{uiLanguage()==='en'&&rows.length===1?'unit':t("个单位")}</small></button>{!series.multi&&seriesEdit(series)}{!usage&&<><Button data-add-existing={addExisting?id:undefined} appearance="subtle" icon={<Add20Regular/>} title={addExisting?(uiLanguage()==='en'?'Add existing models':'添加已有型号'):t("添加家族型号")} aria-label={addExisting?(uiLanguage()==='en'?'Add existing models':'添加已有型号'):t("添加家族型号")} onClick={()=>(addExisting||onAdd)(family!)}/><Button appearance="subtle" icon={<Delete20Regular/>} aria-label={t("删除家族")} onClick={()=>onFamilyDelete(family!)}/></>}</div>
         {show && [...rows].sort((a,b)=>Number(b.is_base)-Number(a.is_base)).map(model=><div key={model.model_uid} data-row-uid={model.model_uid} className={`unit-grid unit-row ${selected===model.model_uid?'unit-selected':''}`} tabIndex={0} onClick={()=>{onSelect(model.model_uid);onEdit(model);}} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(model.model_uid);onEdit(model);}}}>
           {onPick?<input className="import-check" type="checkbox" aria-label={t('选择型号')+' '+uiName(model)} checked={!!model.import_selected} onKeyDown={e=>e.stopPropagation()} onClick={e=>e.stopPropagation()} onChange={e=>onPick(model.model_uid,e.target.checked)}/>:<strong>{snap.numbers[model.model_uid] || (model.source_inventory?.plugin_card&&model.enabled?model.technical_ident:'') || t("草稿")}</strong>}<span><strong>{usageLabel(model)|| uiName(model) || t("未命名")}<SpecialProjectMark records={modelProjects(model)}/>{dots([model])}</strong>{origin(model)}{uiLanguage()==='zh' && (usageLabel(model)||model.name_zh)!==(usageLabel(model,'en')||model.name_en) && <small>{usageLabel(model,'en')||model.name_en}</small>}{snap.visual_preview?.[model.model_uid]?.map((item,i)=><small key={i} title={item}> · {item}</small>)}</span>{users&&usageTags(model)}<span>{model.author || t('待填写')}{onPick&&placement(model).unmapped&&view!=='game'&&<small>{t('当前宿主未映射')}</small>}{view==='game'&&<small>{placement(model).route?.archetype||t('当前宿主未映射')}</small>}</span>{onImport?<Button size="small" onKeyDown={e=>e.stopPropagation()} onClick={e=>{e.stopPropagation();onImport(model.model_uid);}}>{t('加入项目')}</Button>:<Badge appearance="tint" color={model.deleted?'danger':isModelActive(model)?'success':'subtle'}>{model.deleted?t("已删除"):model.host_unmapped?t('当前宿主未映射'):isModelActive(model)?t("生效"):t("待确认")}</Badge>}
         </div>)}
       </div>;})}
       </section>;})}
           </>}
         </div>;
       })}
     </section>;
   });
 }
 if(grid){
   const tiles:GalleryGroup[]=[];
   const real=new Map(realityRolesFor(snap.state).map(r=>[r.id,r]));
   for(const [section,roles] of sections)for(const [role,fs] of roles){
     const key=section+'/'+role;
     const rows=groupSeries(fs).flatMap(([,s])=>s.items.flatMap(([,members])=>[...members].sort((a,b)=>Number(b.is_base)-Number(a.is_base))));
     if(!rows.length)continue;
     const first=rows[0],current=placement(first);
     const item=view==='game'?current.route:real.get(first.reality_role||families.get(first.family_uid)?.reality_role);
     const zh=item?.name||item?.role||'待指定定位';
     tiles.push({key,rows,zh,en:item?.en||translate(zh,'en'),code:item?.code||item?.archetype,
       badge:roleMarks.get(key),marks:<><SpecialProjectMark category records={projectMarks.get(key)}/>{dots(rows)}</>});
   }
   for(const [tag,items] of pendingByCountry(unmatched,families,countries)){
     tiles.push({key:'X/'+tag,code:'X',zh:tag+' · 未分类',en:tag+' · Unclassified',marks:dots(items),rows:items});
   }
   const data:GalleryData={groups:tiles,state:snap.state,info:m=>{
       const use=usage&&country!=='all'?users?.get(m.model_uid)?.find(d=>d.game_tag===country):undefined;
       const card=mergedCard(m.game_card,use?.game_card);
       const name=(lang:'zh'|'en')=>(use&&(card[lang]||card.key))||m['name_'+lang]||'';
       return {zh:name('zh'),en:name('en'),number:snap.numbers[m.model_uid],
         icon:card.icon,origin:origin(m),tag:countries.get(families.get(m.family_uid)?.country_uid)?.source_tag||'GEN',
         marks:<><SpecialProjectMark records={modelProjects(m)}/>{dots([m])}</>};
   }};
   if(renderGallery)return renderGallery(data);
   const byKey=new Map(tiles.map(tile=>[tile.key,tile]));
   return <ModelGallery layout={onPick?undefined:(show,lang)=><>
     {sectionLayout(show,byKey,lang)}
     {tiles.filter(g=>g.code==='X'&&g.key.startsWith('X/')).map(g=><section key={g.key}>
       <div className="category-heading">{lang==='en'?g.en:g.zh}</div>{show(g)}
     </section>)}
   </>} onPick={onPick} key={search} {...data} selected={selected} view={view}
     header={<><ModelLegend/>{!!unsigned.length&&<button className="author-fill" onClick={()=>fillAuthor?.(unsigned)}>{t('批量填写作者')}</button>}</>}
     choose={model=>{onSelect(model.model_uid);onEdit(model);}}/>;
 }
 return <div ref={list} className="hierarchy" data-position-view={view} data-model-list={onPick?undefined:""} role="region" aria-label={t("分级模型列表")}>
   <div className="unit-grid column-labels"><span>{onPick?t("选择"):t("编号")}</span><ModelLegend batch={!!onPick}/>{users&&<span>{uiText("使用国家")}</span>}<span>{unsigned.length?<button className="author-fill" title={t('批量填写作者')} onClick={()=>fillAuthor?.(unsigned)}>{t('作者')} +</button>:t('作者')}</span><span>{onPick?t('操作'):t("状态")}</span></div>
   {sectionLayout()}
   {pendingByCountry(unmatched,families,countries).map(([tag,items])=><section key={tag} data-pending-country={tag}><div className="category-heading">{groupCheck(items,tag)}<CodeName code="X" name={tag+' · '+t("未分类")+' · '+items.length} trailing={dots(items)}/></div>{
     pendingSeries(items).map(([id,series])=><section className="series-group" data-flat={!series.multi} key={id}>
      {series.multi&&<div className="role-heading series-heading">
       <strong><CodeName level="IV" name={series.name+' '+t('系列')}/></strong>
       {!usage&&editSeries&&<Button data-edit-series appearance="subtle" icon={<Edit20Regular/>} aria-label={uiText("编辑系列名称")} title={uiText("编辑系列名称")} onClick={()=>editSeries(series)}/>}
      </div>}
      {series.items.map(([fid,rows])=>{
       const family=families.get(fid)||rows[0]?.pending_family;
       return <div key={fid} className="family-group">
        <div className="family-header">{groupCheck(rows,uiName(family))}
         <strong className="family-heading pending-family"><CodeName level="V" name={family?.series_family_label?.trim()||uiName(family)||uiName(rows[0])||t('未命名家族')}/></strong>
         {!series.multi&&seriesEdit(series)}
        </div>
       {rows.map(model=><div key={model.model_uid} data-row-uid={model.model_uid} className={`unit-grid unit-row ${selected===model.model_uid?'unit-selected':''}`} tabIndex={0} onClick={()=>{onSelect(model.model_uid);onEdit(model);}} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();onSelect(model.model_uid);onEdit(model);}}}>{onPick?<input type="checkbox" className="import-check" aria-label={t("选择")+" "+uiName(model)} checked={!!model.import_selected} onKeyDown={e=>e.stopPropagation()} onClick={e=>e.stopPropagation()} onChange={e=>onPick(model.model_uid,e.target.checked)}/>:<strong>{snap.numbers[model.model_uid]||t("草稿")}</strong>}<span><strong>{uiName(model)}{dots([model])}</strong></span>{users&&usageTags(model)}<span>{model.author||t('待填写')}</span><Badge appearance="tint">{t("待定位")}</Badge></div>)}</div>;})}</section>)}</section>)}
   {snap.visual_preview?._error && <div role="alert">{t("视觉等级预览失败")} · {snap.visual_preview._error.join(' ')}</div>}
   {!groups.size && !unmatched.length && <div className="empty">{t("没有符合条件的单位。")}</div>}
 </div>;
}
