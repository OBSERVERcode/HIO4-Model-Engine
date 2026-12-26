import {useContext,useLayoutEffect,useMemo,useRef,useState,type ReactNode} from 'react';
import {ChevronDown16Regular,ChevronRight16Regular,Grid20Regular,TextBulletList20Regular,ImageOff20Regular} from '@fluentui/react-icons';
import {ProjectActive,useProjectId,type Row,type State} from './api';
import {DisclosureContext,useDisclosure} from './DisclosureSettings';
import LoadingRing from './LoadingRing';
import {sourceFlag} from './ModelIcons';
import {useFlagYears} from './FlagYearSettings';
import {GalleryCard,GroupTitle,type GalleryGroup,type Languages,type TileInfo} from './GalleryCards';
import {LanguageOptions} from './GalleryCards';
import {savePreference} from './preferences';
import {sourceYear} from './flagYears';
import {countryInfo} from './countries';
import {t,uiLanguage} from './i18n';
import './modelGallery.css';

export function ModelLayoutSwitch({grid,change}:{grid:boolean;change:(next:boolean)=>void}){
 return <div className="model-layout-switch" role="group" aria-label={t('型号布局')}>
   {[false,true].map(value=>{
     const label=value?t('网格视图'):t('列表视图');
     return <button key={String(value)} type="button" title={label} aria-label={label} aria-pressed={grid===value}
       data-model-layout={value?'grid':'list'} onClick={()=>{if(grid!==value)change(value)}}>
       {value?<Grid20Regular/>:<TextBulletList20Regular/>}
     </button>;
   })}
 </div>;
}

// Use existing images only. The selected model's live renderer belongs to the main preview.
function thumbnails(state:State,project:string){
 const explicit=new Map<string,Row>(),models=new Map<string,Row>(),families=new Map<string,Row>();
 for(const i of state.icons){
   if(i.deleted||i.enabled===false)continue;
   explicit.set(i.icon_uid,i);
   const index=i.model_uid?models:families,key=i.model_uid||i.family_uid;
   if(key&&!index.has(key))index.set(key,i);
 }
 const resources=new Map(state.resources.filter(r=>!r.deleted).map(r=>[r.resource_uid,r]));
 const appearances=new Map(state.appearances.map(a=>[a.appearance_uid,a.icon_resource_uid]));
 return (m:Row,choice?:string):string|undefined=>{
   if(choice==='原版')return;
   const saved=m.high_icon_png||m.side_icon_png;
   if(!choice&&saved?.startsWith('data:image/png;base64,'))return saved;
   const icon=choice?explicit.get(choice):models.get(m.model_uid)||families.get(m.family_uid);
   const resource=resources.get(icon?.resource_uid||(!choice&&appearances.get(m.appearance_uid)));
   if(!resource)return;
   const preview=/\.dds$/i.test(resource.relative_path)?'&preview=1':'';
   return '/api/resource?project='+encodeURIComponent(project)+'&uid='+encodeURIComponent(resource.resource_uid)+preview;
 };
}

function Thumbnail({src}:{src?:string}){
 const [status,setStatus]=useState<'loading'|'ready'|'error'>('loading');
 if(!src||status==='error')return <span className="tile-missing" title={src?t('图标图片预览失败'):t('暂无图标')}><ImageOff20Regular/>{src?t('图标图片预览失败'):t('暂无图标')}</span>;
 return <>
   {status==='loading'&&<LoadingRing/>}
   <img alt="" src={src} loading="lazy" decoding="async" style={{opacity:status==='loading'?0:1}}
     onLoad={()=>setStatus('ready')} onError={()=>setStatus('error')}/>
 </>;
}

export type {GalleryGroup} from './GalleryCards';
const languageKey='hio4-gallery-language';
export function galleryLanguage():Languages{
 const saved=localStorage.getItem(languageKey);
 return saved==='zh'||saved==='en'||saved==='both'?saved:uiLanguage();
}
export type GalleryData={groups:GalleryGroup[];state:State;info:(m:Row)=>TileInfo};
export function useGalleryCard({state,info}:GalleryData){
 const project=useProjectId();
 const image=useMemo(()=>thumbnails(state,project),[state,project]);
 return (model:Row,flags:boolean,byYear:boolean)=>{
   const data=info(model),src=image(model,data.icon);
   const year=sourceYear(state,model);
   const country=countryInfo(data.tag,state.project,byYear?year:undefined);
   return {...data,model,src,year,country,flag:flags&&src?sourceFlag(state,model,byYear,data.tag):undefined};
 };
}

export default function ModelGallery({groups,state,selected,info,choose,header,view,onPick,layout}:{
 onPick?:(id:string,value:boolean)=>void;
 layout?:(tiles:(group:GalleryGroup)=>ReactNode,language:Languages)=>ReactNode;
 groups:GalleryGroup[];state:State;selected:string|null;info:(m:Row)=>TileInfo;choose:(m:Row)=>void;header:ReactNode;view:string;
}){
 const active=useContext(ProjectActive);
 const byYear=useFlagYears();
 const [language,setLanguage]=useState(galleryLanguage);
 const card=useGalleryCard({state,info,groups});
 const {single}=useContext(DisclosureContext);
 const disclosure=useDisclosure(()=>{
   const current=selected&&groups.find(g=>g.rows.some(m=>m.model_uid===selected));
   const initial=single&&groups.length?[current||groups[0]]:groups;
   return initial.map(g=>({key:g.key,parent:'root'}));
 });
 const list=useRef<HTMLDivElement>(null);
 const opening=useRef<HTMLElement|null>(null);
 // An accordion can remove many rows above the heading that was just clicked.
 useLayoutEffect(()=>{
   const panel=list.current,section=opening.current;
   opening.current=null;
   if(panel&&section)panel.scrollTop+=section.getBoundingClientRect().top-panel.getBoundingClientRect().top;
 });
 useLayoutEffect(()=>{
   const panel=list.current;
   if(!panel)return;
   const focusTile=()=>{
     const tile=panel.querySelector('.unit-selected');
     if(!tile)return;
     const offset=tile.getBoundingClientRect().top-panel.getBoundingClientRect().top;
     const header=tile.closest('.role-group')?.querySelector('.role-heading');
     const top=layout?98:(header?.clientHeight||40)+4;
     if(offset<top||offset+tile.clientHeight>panel.clientHeight)panel.scrollTop+=offset-top;
   };
   const observer=new ResizeObserver(focusTile);
   observer.observe(panel);
   return ()=>observer.disconnect();
 },[selected]);
 const tiles=(group:GalleryGroup)=><div className="model-tiles">{group.rows.map(m=>{
         const tile=card(m,!!state.project.icon_flags,byYear);
         return <GalleryCard check={onPick&&<input className="tile-pick" type="checkbox" aria-label={t("选择")+" "+(m.name_zh||m.name_en)} checked={!!m.import_selected} onChange={e=>onPick(m.model_uid,e.target.checked)}/>} key={m.model_uid} card={tile} language={language} selected={selected===m.model_uid} choose={()=>choose(m)}>
           {active&&<Thumbnail key={tile.src} src={tile.src}/>}
         </GalleryCard>;
       })}</div>;
 return <div ref={list} className="hierarchy model-gallery" data-position-view={view} data-model-list="" role="region" aria-label={t('网格视图')}>
   <div className="gallery-tools">{header}
     <LanguageOptions value={language} change={value=>{setLanguage(value);savePreference(languageKey,value);}}/>
   </div>
   {layout?layout(tiles,language):groups.map(group=>{
     const open=disclosure.isOpen(group.key);
     return <section className="role-group" key={group.key}>
       <button type="button" className="role-heading" aria-expanded={open} onClick={event=>{
         if(!open)opening.current=event.currentTarget.parentElement;
         disclosure.toggle(group.key);
       }}>
         {open?<ChevronDown16Regular/>:<ChevronRight16Regular/>}
         <GroupTitle group={group} language={language}/>
       </button>
       {open&&tiles(group)}
     </section>;
   })}
   {!groups.length&&<div className="empty">{t('没有符合条件的单位。')}</div>}
 </div>;
}
