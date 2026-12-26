import {revealTreeItem} from './revealTreeItem';
import {flushSync} from 'react-dom';
import {blueprintAlpha,HighBlueprint} from './HighBlueprint';
import LoadingRing,{LoadingImage} from './LoadingRing';
import {autoWeights} from './autoWeights';
import {t as uiText} from './i18n';
import SpecialProjectMark,{projectSearch} from './SpecialProjectMark';
import type {GamePoint} from './ProjectHistory';
import CodeName from './CodeName';
import {catalogue} from './catalog';
import {gamePositions,gamePositionName} from './gamePositions';
import {sourceTag} from './CountrySharing';
import {CountryIdentity} from './CountryLanguage';
import {FieldLabel,fieldText,useAdvanced} from './DisplayMode';
import {useUiLanguage} from './i18n';
import {useLayoutEffect,useContext,useEffect,useState,useMemo,useRef} from 'react';
import {createPortal} from 'react-dom';
import {selectPositioning} from './SearchSelect';
import {countryLabel} from './countries';
import {Button,Dropdown,Option,Input,Text} from '@fluentui/react-components';
import {Beaker20Regular,BuildingFactory20Regular,DesignIdeas20Regular,Image24Regular,Box24Regular,Edit16Regular,Search20Regular,ArrowRight16Regular} from '@fluentui/react-icons';
import InlineEditor from './InlineEditor';
import {ProjectActive,useProjectBridge,useProjectId,type Row,type State} from './api';
import {useSaveHandler,useSpace} from './ProjectTabs';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import AssetPreview,{artworkProfile} from './AssetPreview';
import {sourceYear} from './flagYears';
import {useIconFlag} from './ModelIcons';
import IconFrame from './IconFrame';
import {nativeIconCanvas} from './RenderedIcons';
import HighModel from './HighModel';
import ArtworkPicker from './ArtworkPicker';
import IconPanel from './IconImportDialog';
import type {PreviewSource} from './Artwork';
import type {Snapshot} from './api';
import type {ArtKind} from './ArtworkPanel';
import './gameInterface.css';
import FieldTree,{type Native} from './NativeFields';

import {PluginFields,RoleInfo} from './RoleInfo';
import {NameMatrix,labelData,resolveNames} from './NameFields';
import {issue,labelFor,mergedCard,type Jump,type Tier} from './GameBinding';
type Link=[string,string,string];
type Catalog={titleWork?:string;hostTags?:string[];native:Native;cardIds:Record<string,string>;host:string;tiers:Tier[];links:Link[];preview:Link[]};
function locate(data:Catalog,target:Jump){
 const matches=[...data.links,...data.preview].filter(([,,uid])=>uid===target.uid);
 const local=matches.filter(([tag])=>tag===target.tag);
 return local.find(([,eq])=>eq===target.slot)||local[0]||matches[0];
}
const stages=['科技','生产','设计器'];
const examples=['modern_tank_chassis_7','heavy_tank_chassis_3','motorized_equipment_1'];
const titleOf=(t:Tier)=>uiText(t.equipment==='heavy_tank_chassis_3'?'先进重型坦克':t.name);
const original='原版', best='最高权重';

function ModelArt({src,flag,high,live}:{src:string;flag?:string;high?:boolean;live?:boolean}){
 return <IconFrame flag={flag}><img data-high-image={high?'icon':undefined} data-live-icon={live||undefined} data-saved-side={!high&&!live||undefined}
    src={src} alt={uiText('装备图标')}/></IconFrame>;
}
function Art({icon}:{icon?:Row}){
 return <IconFrame><ResourceArt icon={icon}/></IconFrame>;
}
function ResourceArt({icon}:{icon?:Row}){
 const project=useProjectId();
 const [failed,setFailed]=useState('');
 const id=icon?.resource_uid;
 if(icon?.url&&failed!==icon.url)return <LoadingImage data-host-icon={icon.key} src={icon.url} alt={uiText("宿主图标")} onError={()=>setFailed(icon.url)}/>;
 if(!id||failed===id)return <span className="gi-placeholder"><Image24Regular/>{icon?uiText("资源未连接"):uiText("沿用宿主")}</span>;
 return <LoadingImage data-host-icon={icon?.key} src={'/api/resource?project='+encodeURIComponent(project)+'&uid='+encodeURIComponent(id)+'&preview=1'} alt={uiText("装备图标")} onError={()=>setFailed(id)}/>;
}
function TechnologyNavigation({state,tiers,current,groups,searching,select}:{
 state:State;tiers:Tier[];current:string;groups:Map<string,string[]>;searching:boolean;select:(id:string)=>void
}){
 const {categories,routes}=useMemo(()=>{
   const routes=new Map(state.routes.map(r=>[r.archetype,r]));
   for(const route of gamePositions(state))routes.set(route.archetype,route);
   return {categories:catalogue(state.project),routes};
 },[state]);
 const tree=new Map<string,Map<string,Map<string,Tier[]>>>();
 for(const tier of tiers){
   const route=routes.get(tier.role);
   const major=route?.major_class||'other',middle=route?.subrange||'other';
   if(!tree.has(major))tree.set(major,new Map());
   const sections=tree.get(major)!;
   if(!sections.has(middle))sections.set(middle,new Map());
   const roles=sections.get(middle)!;
   if(!roles.has(tier.role))roles.set(tier.role,[]);
   roles.get(tier.role)!.push(tier);
 }
 const active=tiers.find(t=>t.equipment===current);
 const branch=routes.get(active?.role);
 const codes=[...new Set([...categories.map(c=>c.code),...tree.keys()])];
 return <div className="gi-tech-nav">{codes.map(code=>{
   const sections=tree.get(code);
   if(!sections)return null;
   const category=categories.find(c=>c.code===code);
   return <details key={code} open={searching||code===(branch?.major_class||'other')}>
    <summary><CodeName level="I" code={category?.code} name={category?.name||'其他装备'}/></summary>
    {[...sections].map(([key,roles])=>{
      const middle=category?.children?.find((m:Row)=>m.key===key);
      return <details key={key} open={searching||roles.has(active?.role||'')}>
       <summary><CodeName level="II" code={middle?.code} name={middle?.name||(key==='other'?'其他系列':key)}/></summary>
       {[...roles].map(([role,years])=>{
         const route=routes.get(role);
         const selected=years.find(t=>t.equipment===current);
         const target=selected||years.find(t=>groups.has(t.equipment))||years[0];
         const name=route?gamePositionName(route):uiText(target.name);
         return <div className="gi-nav-role" key={role}>
          <button data-role={role} aria-pressed={!!selected} onClick={()=>select(target.equipment)}>
           <CodeName level="III" code={route?.code} name={name} trailing={<SpecialProjectMark category records={years.flatMap(t=>t.special||[])}/>}/>
          </button>
         </div>;
       })}
      </details>;
    })}
   </details>;
 })}</div>;
}
export default function GameInterface({state,onIconImported,selected,onSave,busy,openSource,jump,reportGame,restoreGame}:{onIconImported:(s:Snapshot,r:Row)=>void;reportGame:(point:GamePoint)=>void;restoreGame?:Row;openSource:(target:Jump)=>void;jump?:Jump;state:State;selected:string|null;onSave:(next:State)=>Promise<unknown>;busy:boolean}){
 const iconFlag=useIconFlag();
 const bridge=useProjectBridge(),project=useProjectId();
 const {fileAction,busy:locked}=useSpace();
 const advanced=useAdvanced(),en=useUiLanguage()==='en';
 const [view,setView]=useState<'preview'|'tree'|'source'>('preview');
 const currentView=advanced?view:'preview';
 const [data,setData]=useState<Catalog>();
 const mainPane=useRef<HTMLElement>(null);
 const scroll=useRef({preview:0,tree:0,source:0});
 useLayoutEffect(()=>{
   if(mainPane.current)mainPane.current.scrollTop=scroll.current[currentView];
 },[currentView,advanced]);
 const [error,setError]=useState('');
 const [tag,setTag]=useState('');
 const [eq,setEq]=useState('');
 const [filter,search]=useState('');
 // 0 and 1 share the research page but edit separate configuration records.
 const [step,go]=useState(jump?2:0);
 const designer=step===2;
 const unlockPane=useRef<HTMLElement>(null);
 const [returnToUnlock,setReturnToUnlock]=useState(false);
 useLayoutEffect(()=>{
   if(returnToUnlock&&!designer){
     unlockPane.current?.scrollIntoView({block:'start'});
     setReturnToUnlock(false);
   }
 },[returnToUnlock,designer]);
 const treePane=useRef<HTMLElement>(null);
 useLayoutEffect(()=>{
   const tree=treePane.current;
   if(!tree||currentView!=='preview')return;
   const center=()=>{
     const item=tree.querySelector<HTMLElement>('.gi-nodes [aria-pressed=true]');
     if(!item||!tree.clientWidth)return;
     const r=item.getBoundingClientRect(),p=tree.getBoundingClientRect();
     tree.scrollLeft+=r.left-p.left+(r.width-tree.clientWidth)/2;
     const header=tree.querySelector<HTMLElement>('.gi-caption')?.offsetHeight||0;
     if(tree.scrollHeight>tree.clientHeight){
       // Start on a whole row below the sticky title when locating a year.
       const desired=r.top+(r.height-tree.clientHeight+header)/2;
       const rows=Array.from(tree.querySelectorAll<HTMLElement>('.gi-nodes button'));
       const first=rows.find(row=>row.getBoundingClientRect().top>=desired)??item;
       tree.scrollTop+=first.getBoundingClientRect().top-p.top-header-12;
     }
   };
   const observer=new ResizeObserver(center);
   const wheel=(event:WheelEvent)=>{
     if(event.ctrlKey||event.shiftKey||event.deltaX||tree.scrollWidth<=tree.clientWidth||getComputedStyle(tree).overflowY!=='hidden')return;
     event.preventDefault();
     tree.scrollLeft+=event.deltaY*(event.deltaMode===1?16:1);
   };
   tree.addEventListener('wheel',wheel,{passive:false});
   observer.observe(tree);
   center();
   return ()=>{
     observer.disconnect();
     tree.removeEventListener('wheel',wheel);
   };
 },[eq,designer,tag,data,currentView]);
 const [production,setProduction]=useState(jump?.production||'');
 const [restoreName,resetName]=useState(false);
 const [field,focus]=useState('');

 const anchor=useRef<HTMLElement|null>(null);
 const visible=useContext(ProjectActive);

 const [lang,setLang]=useState<'zh'|'en'>(en?'en':'zh');
 const [draft,setDraft]=useState<Row>({});
 const [trial,tryModel]=useState('');
 const [iconTrial,tryIcon]=useState('');
 const [cardId,setCard]=useState('');
 const [iconSearch,findIcon]=useState('');
 const [binding,setBinding]=useState('');
 const [moving,setMoving]=useState(false);
 const [art,setArt]=useState<Row>({});
 const cache=useRef(new Map<string,Row>());
 const loadingTier=data?.tiers.find(t=>t.equipment===eq);
 const lookup=step===2?loadingTier:data?.tiers.find(t=>t.equipment===loadingTier?.base)||loadingTier;
 const hostKey=[project,state.project.revision,data?.host,state.project.game_root,state.project.model_import?.host_path,tag,lookup?.equipment].join('|');
 const hostArt=art.id===hostKey?art:{};
 // Keep host inspection out of project drafts, route history and export.
 const [previewSource,setPreviewSource]=useState<PreviewSource>();
 const [temporary,setTemporary]=useState<{uid:string;url:string}>();
 const [renders,setRenders]=useState<{scope:string;icon?:string;blueprint?:string}>();
 const [contourTarget,setContourTarget]=useState<HTMLDivElement|null>(null);
 const [hostTrial,setHostTrial]=useState('');
 useEffect(()=>{setHostTrial('');},[hostKey,eq,step,visible]);
 const activeConfig=draft[[data?.host,tag,lookup?.equipment].join('/')]??state.project.interface_configs?.[[data?.host,tag,lookup?.equipment].join('/')];
 const stageOptions=activeConfig?.[stages[step]]||{};
 const needsHost=/(chassis|airframe|ship_hull)/.test(lookup?.role||'')||step!==2||
   (activeConfig?.blueprintPicture||'host')==='host'||(activeConfig?.blueprintTheme||'host')==='host'||
   !stageOptions.模型||stageOptions.图标===original||stageOptions.模型===original||stageOptions.装备匹配===original||!!iconTrial||!data?.links.some(x=>x[0]===tag&&x[1]===lookup?.equipment);
 const hostPending=!!(visible&&tag&&lookup&&needsHost&&!hostArt.id);
 useEffect(()=>{
   if(!visible||!tag||!lookup||!needsHost)return;
   const cached=cache.current.get(hostKey);
   if(cached){setArt(cached);return;}
   let live=true;
   const timer=setTimeout(()=>{
     bridge<Row>('interface_host_art',{revision:state.project.revision,tag,equipment:lookup.equipment,unit:lookup.unit,sprite:lookup.sprite}).then(result=>{
       if(!live)return;
       const item={...result,id:hostKey};
       if(cache.current.size>=12)cache.current.delete(cache.current.keys().next().value!);
       cache.current.set(hostKey,item);setArt(item);
     }).catch(e=>{if(live)setArt({id:hostKey,error:e.message});});
   },230);
   return ()=>{live=false;clearTimeout(timer);};
 },[hostKey,visible,needsHost,bridge]);

 const rev=state.project.revision;
 useLayoutEffect(()=>{
   if(!restoreGame)return;
   const p=restoreGame;
   setTag(p.tag);setEq(p.eq);go(p.step);setProduction(p.production);setCard(p.cardId);
   tryModel(p.trial);tryIcon(p.iconTrial);resetName(p.restoreName);focus(p.field);
   setLang(p.lang);setView(p.view);search(p.filter);setBinding(p.binding);
 },[restoreGame]);
 useLayoutEffect(()=>{
   if(!data||!tag||!eq)return;
   reportGame({route:{tag,eq,step,production,cardId,trial,iconTrial,restoreName,field,lang,view,filter,binding},
      draft,apply:setDraft,revision:rev});
 },[reportGame,data,tag,eq,step,production,cardId,trial,iconTrial,restoreName,field,lang,view,filter,binding,draft,rev]);
 useEffect(()=>{
   let live=true;
   bridge<Catalog>('interface_catalog',{revision:rev}).then(next=>{
     if(!live)return;
     setData(next);
     if(data||restoreGame)return;
     const match=jump?locate(next,jump):next.links.find(x=>x[2]===selected);
     if(jump){
        if(match)tryModel(match[2]);
        if(!match){setError(uiText("该型号没有可用的国家与科技部署，请先在模型管理中关联定位。"));go(0);}
        else if(jump.slot&&jump.slot!==match[1]){setProduction('');setError(uiText("原部署已改变，已定位至当前可用档位。"));}
     }
     setTag(old=>old||match?.[0]||(next.links.some(x=>x[0]==='USA')?'USA':next.links[0]?.[0]||'USA'));
     setEq(old=>old||match?.[1]||(next.links.some(x=>x[0]==='USA'&&x[1]===examples[0])?examples[0]:next.links[0]?.[1]||''));
     setCard(old=>old||match?.[2]||'');
   }).catch(e=>{if(live)setError(e.message);});
   return ()=>{live=false;};
 },[bridge,rev]);
 // Apply the same preview as clicking the row, once on entry. A catalog
 // refresh after saving must not undo a later selection or history restore.
 useLayoutEffect(()=>{
    if(!jump||!data?.tiers.length||restoreGame||!designer||cardId!==jump.uid)return;
    simulate(cardId);
 },[!!data]);
 useEffect(()=>{
    if(!jump||!data||!cardId||!designer)return;
    const pending=requestAnimationFrame(()=>{
      revealTreeItem(document.getElementById('gi-nav-'+project)?.querySelector('[data-role][aria-pressed=true]'));
      document.getElementById('session-'+project)?.querySelector('.gi-match.is-current')?.scrollIntoView({block:'center'});
    });
    return ()=>cancelAnimationFrame(pending);
 },[!!data,jump,project]);
 const models=useMemo(()=>new Map<string,Row>(state.models.map(m=>[m.model_uid,m])),[state.models]);
 const {groups,pending,listed}=useMemo(()=>{
   function collect(links:Link[]=[]){
     const map=new Map<string,string[]>();
     for(const [c,e,u] of links)if(c===tag&&models.get(u)?.enabled){
       if(!map.has(e))map.set(e,[]);
       if(!map.get(e)!.includes(u))map.get(e)!.push(u);
     }
     return map;
   }
   const groups=collect(data?.links),pending=collect(data?.preview);
   const listed=new Map(groups);
   for(const [eq,ids] of pending)listed.set(eq,[...groups.get(eq)||[],...ids]);
   return {groups,pending,listed};
 },[data,tag,models]);
 const saved=state.project.interface_configs||{};
 const dirty=Object.keys(draft).length>0;
 async function persist(copy:boolean){
   if(busy||moving)throw Error('请等待项目读取完成');
   const {'@highIcons':pins={},...settings}=draft;
   if(dirty)for(const [key,config] of Object.entries(settings)){
     if(key.endsWith('/@short')||key.endsWith('/@full')){
       for(const [id,values] of Object.entries(config) as [string,Row][]){
          if(!/^[A-Za-z0-9_.-]+$/.test(id)||key.endsWith("/@short")!==id.endsWith("_short")||Object.values(values).some(v=>/["$\r\n]/.test(String(v))))throw Error(id+' · 名称请输入纯文本，不含双引号、美元符号或换行');
       }
       continue;
     }
     for(const c of Object.values(config.cards||{}) as Row[]){
       const why=issue(c,state.icons);if(why)throw Error(key+' · '+why);
     }
     for(const extra of config.presets||[]){
        for(const part of ['名称','副标题']){
           const n=extra.fields[part];
           if(n?.mode==='key'&&!/^[a-zA-Z0-9_]+$/.test(n.key||''))throw Error(key+' · 预设键无效');
           if(n?.mode==='text'&&!n.zh?.trim()&&!n.en?.trim())throw Error(key+' · 预设名称为空');
        }
        if(extra.fields.图标==='图库'&&!extra.fields.图片)throw Error(key+' · 预设缺少图片');
     }
     if(stages.some(stage=>config[stage]?.图标==='图库'&&!config[stage]?.图片))throw Error(key+' · 请选择图库图片');
     for(const stage of stages)for(const prop of ['名称','副标题','描述']){
       const n=config?.[stage]?.[prop];
       if(n?.mode==='key'&&!/^[a-zA-Z0-9_]+$/.test(n.key||''))throw Error(key+' · '+stage+' 请填写有效本地化键');
       if(n?.mode==='text'&&!n.zh?.trim()&&!n.en?.trim())throw Error(key+' · '+stage+' 请填写自定义名称');
     }
   }
   const all={...saved,...settings};
   for(const k of Object.keys(all))if(!Object.keys(all[k]).length)delete all[k];
   const next={...state,models:state.models.map(m=>{
     if(!Object.hasOwn(pins,m.model_uid))return m;
     const copy={...m};
     if(pins[m.model_uid])copy.high_icon_png=pins[m.model_uid];
     else delete copy.high_icon_png;
     return copy;
   }),project:{...state.project,interface_schema:3,interface_configs:all}};
   if(copy)return {revision:rev,state:dirty?next:undefined};
   if(dirty){await onSave(next);setDraft({});}
   else await bridge('check_saved',{revision:rev});
   return true;
 }
 useSaveHandler('draft',persist);
 if(!data||!data.tiers.length)return <main className="main"><div className="card">{error||(data?uiText("当前宿主没有可用的科技目录。"):<><LoadingRing/> {uiText("读取科技与装备…")}</>)}</div></main>;
 const tags=[...new Set([...(data.hostTags||[]),...data.links.map(x=>x[0]),...state.deployments.map(d=>d.game_tag).filter(t=>t&&t!=='GEN'),tag])].sort();
 const active=data.tiers.find(t=>t.equipment===eq)||data.tiers[0];
 const tech=data.tiers.filter(t=>t.technology===active.technology);
 const base=tech.find(t=>t.equipment===active.base)||active;
 const sameTech=tech.filter(t=>t.base===active.base);
 const roots=tech.filter(t=>t.base===t.equipment);
 const tier=step===2?active:base;
 const role=tier.role;
 const slot=tier.equipment;
 const stage=stages[step];
 const configAt=(equipment:string):Row=>{
   const id=[data.host,tag,equipment].join('/');
   return draft[id]??saved[id]??{};
 };
 const key=[data.host,tag,slot].join('/');
 const cfg=configAt(slot);
 const baseConfig=configAt(base.equipment);
 const presets:Row[]=baseConfig.presets||[];
 const preset=presets.find(p=>p.uid===production);
 const visiblePresets=presets.filter(p=>advanced||p.source==='项目预设'||p===preset);
 const blocked=!!preset&&preset.source!=='项目预设';
 const researchScope=data.host+'/*/@tech/'+base.technology;
 const researchChoice=(draft[researchScope]??saved[researchScope])?.科技?.名称??baseConfig.科技?.名称;
 const researchFields={...baseConfig.科技,名称:researchChoice};
 const rawProduction=preset?.fields||baseConfig.生产||{};
 const titleFollow=state.project.interface_name_follow||{};
 const autoProduction=!preset&&(!rawProduction.名称?.mode||['定位年份','自动'].includes(rawProduction.名称.mode));
 const followsResearch=!preset&&rawProduction.名称?.mode==='跟随科研'||titleFollow.Name3===true&&autoProduction;
 const follows=(key:string)=>rawProduction[key]==='跟随科研'||(!rawProduction[key]&&
    (key!=='模型'||!!baseConfig.科技?.模型&&baseConfig.科技.模型!==original));
 const inheritProduction=follows('图标');
 const productionFields={...rawProduction,
   ...(inheritProduction?{图标:baseConfig.科技?.图标||original,图片:baseConfig.科技?.图片}:{}),
   模型:follows('模型')?baseConfig.科技?.模型||original:rawProduction.模型||original};
 const fields=step===1?rawProduction:step===0?researchFields:cfg[stage]||{};
 const ids=groups.get(slot)||[];
 const waiting=pending.get(slot)||[];
 const candidates=listed.get(slot)||[];
 const deployments=new Map(state.deployments.filter(d=>!d.deleted&&d.enabled!==false&&d.game_tag===tag).map(d=>[d.model_uid,d]));
 const countryCard=(u:string)=>mergedCard(models.get(u)?.game_card,deployments.get(u)?.game_card);
 const row=(u:string)=>mergedCard(countryCard(u),cfg.cards?.[u]);
 const {weights,overflow}=autoWeights(ids,models,tier.year,cfg.默认);
 const def=weights.keys().next().value||'';
 const weight=(u:string)=>weights.get(u)||'—';
 const iconWeight=weight;
 const current=candidates.includes(cardId)?cardId:def;
 const design=cfg.设计器||{};
 // The family owns the source model even when its deployment has a local name or icon.
 function originOf(uid:string){
   const m=models.get(uid);
   return m?sourceTag(state,m):'GEN';
 }
 function originBadge(uid:string,compact=false){
   const origin=originOf(uid);
   if(!compact&&(!origin||origin==='GEN'||origin===tag))return null;
   return <small className="gi-origin" data-origin={origin||'GEN'}>
     {!compact&&(en?'Source country':'来源国')}<CountryIdentity tag={origin||'GEN'} year={sourceYear(state,models.get(uid))} project={state.project} size="small"/>
   </small>;
 }
 const simple=!/(chassis|airframe|ship_hull)/.test(role);
 const icons=state.icons.filter(i=>!i.deleted&&i.enabled!==false&&i.relative_path);
 const iconOf=(uid:string)=>{
    if(!uid)return undefined;
    const override=row(uid).icon;
    if(override)return icons.find(i=>i.icon_uid===override);
    const all=icons.filter(i=>i.model_uid===uid&&i.add_to_pool!==false);
    const local=all.filter(i=>!i.game_tag||i.game_tag===tag);
    const family=state.families.find(f=>f.family_uid===models.get(uid)?.family_uid);
    const origin=state.countries.find(c=>c.country_uid===family?.country_uid)?.source_tag;
    const pool=local.length?local:all.filter(i=>i.game_tag===origin);
    const score=(i:Row)=>Number(i.auto_binding===false)*16+Number(!!i.prefer_pool_icon)*8+Number(i.equipment===slot)*4+Number(i.game_tag===tag)*2+Number(!!i.default_for_chassis);
    return pool.filter(i=>pool.length===1||!i.equipment||i.equipment===slot||i.archetype===role).sort((a,b)=>score(b)-score(a)||String(a.icon_uid).localeCompare(b.icon_uid))[0];
 };
 const cardName=(u:string)=>names.shortText(row(u).key)||labelFor(models.get(u)!,row(u),lang,role);
 const renderText=(n:Row,defaultValue:string)=>n?.mode==='自动'&&def?cardName(def):n?.mode==='text'?n[lang]||n.zh||n.en||defaultValue:n?.mode==='key'?names.shortText(n.key)||n.key||defaultValue:defaultValue;
 const typeScope=data.host+'/*/@type/'+slot;
 const sharedType=(draft[typeScope]??saved[typeScope])?.生产?.副标题;
 const localType=slot===base.equipment?rawProduction:cfg.生产||{};
 const subtitleFields=preset&&slot===base.equipment?rawProduction:{...localType,副标题:sharedType??localType.副标题};
 const blueprint=step===2&&field==='副标题';
 const previewFields=designer?fields:researchFields;
 const inheritsModel=designer&&slot===base.equipment&&!fields.模型;
 const initial=(type:string)=>previewFields[type]||(type==='模型'&&inheritsModel?productionFields.模型:designer?best:original);
 const resolve=(v:string,icon=false)=>{
   if(v!==best)return v===original?'':ids.includes(v)?v:'';
   const score=icon?iconWeight:weight;
   return [...ids].sort((a,b)=>Number(score(b))-Number(score(a))||data.cardIds[a].localeCompare(data.cardIds[b]))[0]||'';
 };
 const researchHost=hostArt.researchModel||hostArt;
 const productionHost=follows('模型')?researchHost:hostArt.productionModel||hostArt;
 const stageHost=!designer?researchHost:inheritsModel?productionHost:hostArt.productionModel||hostArt;
 function hostLabel(entry:Row){
   if(entry.models_tie)return en?entry.models_tie+' candidates · no default confirmed':entry.models_tie+' 个候选 · 默认未确定';
   const source:Row=en?{visual:'Visual level '+entry.visualLevel,registry:'Registry match',pool:'Pool weight',sprite:'Entity match',declaration:'Declared model',technology:'Technology match'}:
     {visual:'视觉等级 '+entry.visualLevel,registry:'登记匹配',pool:'资源池权重推选',sprite:'实体名匹配',declaration:'文件指定',technology:'科技名匹配'};
   return entry.models?[entry.previewUnit==='battleship'?(en?'Battleship preview':'战列舰预览'):'',source[entry.via],entry.models,entry.artScope==='installed'?(en?'Installed assets incl. DLC':'本机资源含 DLC'):''].filter(Boolean).join(' · '):(en?'Host':'沿用宿主');
 }
 const model=candidates.includes(trial)?trial:resolve(initial('模型'));
 const sourceUid=model||def;
 const physical=model&&(waiting.includes(model)?model:row(model).model||model);
 const fromHost=!model&&(!ids.length||initial('模型')===original);
 const evidence:Record<string,Row>=stageHost.previewOptions||{};
 const alternatives:string[]=fromHost?[...new Set<string>([...(stageHost.models_candidates||[]),...Object.keys(evidence)])].filter(name=>name!==stageHost.models):[];
 function trialLabel(entity:string){
   const entry=evidence[entity];
   if(!entry)return entity;
   return entry.via==='visual'?(en?'Visual level ':'视觉等级 ')+entry.level+' · '+entity:(en?'Pool ':'资源池 ')+entry.weight+' · '+entity;
 }
 const inspecting=alternatives.includes(hostTrial)?hostTrial:'';
 const hostEntity=fromHost&&(inspecting||stageHost.models);
 const trialInfo=evidence[inspecting||stageHost.models];
 const poolSource=trialInfo||stageHost.models_pool;
 const poolHint=poolSource?.via==='visual'?[poolSource.file,poolSource.base,poolSource.sprite,trialLabel(inspecting)].join(' · '):
   poolSource?[poolSource.layer,poolSource.file+' L'+poolSource.line,
   (en?'Weight ':'权重 ')+poolSource.weight].join(' · '):'';
 const libraryModel=fromHost&&!inspecting&&stageHost.libraryUid?models.get(stageHost.libraryUid):undefined;
 const modelResource=libraryModel||(hostEntity?{model_uid:'@host:'+hostEntity,source_recipe:{entity:hostEntity,source_path:'host'},source_inventory:{},name_zh:hostEntity}:candidates.includes(physical)?models.get(physical):undefined);
 const iconChoice=iconTrial||initial('图标');
 const iconId=waiting.includes(iconTrial)?iconTrial:resolve(iconChoice,true);
 const direct=iconChoice==='图库';
 const hostPicture=!designer||(simple&&inheritProduction)?hostArt.tech:hostArt.production;
 const icon=direct?icons.find(i=>i.icon_uid===(iconTrial==='图库'?productionFields.图片:previewFields.图片)):iconOf(iconId)||hostPicture;
 const productionModel=resolve(productionFields.模型);
 const productionIcon=resolve(productionFields.图标,true);
 const productionArt=productionFields.图标==='图库'?icons.find(i=>i.icon_uid===productionFields.图片):iconOf(productionIcon)||(inheritProduction?hostArt.tech:hostArt.production);
 const nameScope=(national:boolean,short:boolean)=>[data.host,national?tag:'*',short?'@short':'@full'].join('/');
 const nameConfig=(n:boolean,s:boolean)=>draft[nameScope(n,s)]??saved[nameScope(n,s)]??{};
 const manual={...nameConfig(false,false),...nameConfig(true,false),...nameConfig(false,true),...nameConfig(true,true)};
 const blankBase=(r:Tier)=>r.equipment===r.base&&/(chassis|airframe|ship_hull)/.test(r.role+' '+r.equipment);
 for(const r of data.tiers)if(blankBase(r)){
    delete manual[r.equipment];delete manual[tag+'_'+r.equipment];
 }
 const overrides={...manual};
 const autoType=(!subtitleFields.副标题?.mode||['定位年份','自动'].includes(subtitleFields.副标题.mode))&&Object.keys(tier.defaults||{}).length;
 if(autoType)overrides[slot]={...tier.defaults,...manual[slot]};
 const writeName=(id:string,national:boolean,values:Row)=>{
    const short=id.endsWith('_short');
    const next={...nameConfig(national,short)};
    const clean=Object.fromEntries(Object.entries(values).filter(([,v])=>String(v).trim()));
    if(Object.keys(clean).length)next[id]=clean;else delete next[id];
    change(next,nameScope(national,short),true);
 };
 const names=resolveNames({titleWork:data.titleWork,followProduction:titleFollow.Name3===true,autoTitle:autoType&&!manual[slot]?.[lang]?slot:undefined,overrides,tier,base,tech,tag,lang,translations:data.native.translations,settings:researchFields,
     production:rawProduction,subtitle:subtitleFields,model:model||def,groups,cardIds:data.cardIds,
     modelKey:(u,id)=>mergedCard(countryCard(u),configAt(id).cards?.[u]).key,config:configAt,simple,hasPreset:!!preset});
 const typeText=overrides[slot]?.[lang]||names.type.value||titleOf(tier)+'（'+tier.year+'）';
 const nativeText=names.production.value||titleOf(base)+'（'+base.year+'）';
 const researchText=renderText(researchChoice?.mode==='自动'?undefined:researchChoice,
    researchChoice?.mode==='原版'?names.technology.value||titleOf(base):
    base.research_defaults?.[lang]||names.technology.value||titleOf(base));
 const followsType=autoType&&titleFollow.Name4===true&&!manual[slot]?.[lang]&&!preset;
 const subtitle=followsType?researchText:autoType?typeText:renderText(subtitleFields.副标题,typeText);
 const productionText=followsResearch?researchText:autoProduction?base.production_defaults?.[lang]||nativeText:
    renderText(productionFields.名称,nativeText);
 const useProductionName=restoreName||design.选模换名===false||design.覆盖原版型号名===false;
 const fallback=titleOf(tier)+' · '+(tier.year||'—');
 function name(prop='名称'){
   const n=previewFields[prop]||{};
   if(prop==='名称'&&!designer)return researchText;
   if(prop==='名称'&&useProductionName)return productionText;
   if(prop==='名称'&&step===2)return model||def?cardName(model||def):fallback;
   if(prop==='副标题')return subtitle;
   if(n.mode==='text')return n[lang]||n.zh||n.en||'填写名称';
   if(n.mode==='key')return names.shortText(n.key)||n.key||'填写本地化键';
   if(prop==='描述')return uiText(tier.projectOnly?'沿用宿主特殊项目描述':'沿用宿主科技描述');
   if((n.mode==='自动'||(!n.mode&&step===2))&&def)return cardName(def);
    return !designer?names.technology.value||fallback:fallback;
 }
 function clearTrial(){tryModel('');tryIcon('');resetName(false);}
 function change(next:Row,target=key,preserve=false){
    if(!preserve)clearTrial();
    setDraft(prev=>{
      const out={...prev,[target]:next};
      if(JSON.stringify(saved[target]||{})===JSON.stringify(next))delete out[target];
      return out;
    });
 }
 const update=(v:Row)=>step===0&&Object.hasOwn(v,'名称')?
   change({科技:{名称:v.名称}},researchScope):Object.hasOwn(v,'副标题')&&!(preset&&slot===base.equipment)?
   change({生产:{副标题:v.副标题}},typeScope,true):blueprint?
   (preset&&slot===base.equipment?change({...cfg,presets:presets.map(p=>p===preset?{...p,fields:{...rawProduction,...v}}:p)},key,true):
    change({...cfg,生产:{...cfg.生产,...v}},key,true)):step===1&&preset?
   change({...cfg,presets:presets.map(p=>p===preset?{...p,fields:{...fields,...v}}:p)}):
   change({...cfg,[stage]:{...cfg[stage],...v}});
 function select(id:string){if(step===1)go(0);setEq(id);setCard('');focus('');clearTrial();setBinding('');setError('');setProduction('');}
 function switchRole(id:string){select(id);setProduction(production);if(field==='定位详情'&&step===2)focus('定位详情');}
 function stageTo(i:number){
    if(i===2&&designer)return;
    if(i===0)setProduction('');
    if(i===1)setReturnToUnlock(true);
    go(i);focus('');clearTrial();
    if(i===2&&step!==2&&active===base){
       const design=baseConfig.设计器||{};
       const selected=productionModel;
       if(selected&&(preset||!design.模型)){
          setCard(selected);if(preset&&design.模型)tryModel(selected);
          if(preset||!design.图标)tryIcon(productionFields.图标||selected);
       }
    }
 }
 function source(u:string){
    if(dirty||busy||moving||locked)return;
    if(waiting.includes(u))return openSource({uid:u,tag,slot,production});
    openSource({uid:u,tag,slot,production,binding:{key,role,weight:weight(u),
      options:ids.map(uid=>({uid,name:models.get(uid)?.name_zh||uid}))}});
 }
 function inspect(f:string){focus(f);findIcon('');setBinding('');}

 const siblings=data.tiers.filter(t=>t.role===role).sort((a,b)=>Number(!!a.projectOnly)-Number(!!b.projectOnly)||a.year-b.year);
 const projectName=(t:Tier)=>t.projectOnly?data!.native.translations[lang]?.[t.technology]?.text||t.technology:titleOf(t);
 const projectList=(t:Tier)=>(t.special||[]).map(p=>data!.native.translations[lang]?.[p.project]?.text||p.project).join(' / ');

 const matches=data.tiers.filter(t=>!filter||[t.name,titleOf(t),t.year,t.equipment,t.technology,projectSearch(t.special),projectList(t),...(listed.get(t.equipment)||[]).map(u=>labelFor(models.get(u)!,mergedCard(countryCard(u),configAt(t.equipment).cards?.[u]),lang,t.role))].join(' ').toLowerCase().includes(filter.trim().toLowerCase()));
 const order=(e:string)=>examples.includes(e)?examples.indexOf(e):listed.has(e)?3:4;
 matches.sort((a,b)=>order(a.equipment)-order(b.equipment)||a.name.localeCompare(b.name,'zh')||Number(!!a.projectOnly)-Number(!!b.projectOnly)||a.year-b.year);
 const nav=document.getElementById('gi-nav-'+project);
 const common=(uid:string)=> <option key={uid} value={uid}>{cardName(uid)}</option>;
 const affected=[...data.links,...data.preview].filter(x=>x[2]===current);
 
 const missing=Object.keys(cfg.cards||{}).filter(u=>!ids.includes(u));
 function editUnlock(f:string){go(1);inspect(f)}
 function editPreview(f:string){if(!designer)go(0);inspect(f)}
 const titlePart=!designer?1:useProductionName?3:6;
 const part=field==='副标题'?4:field==='描述'?2:step===1?3:titlePart;
 const diag=names.info(part);
 const refKey=names.nativeRefs[part]?.key;
 const rawName=refKey?names.resolveText(refKey,lang,true):undefined;
 const titleRef=names.refs[titlePart];
 const nameSettings=(field==='副标题'?subtitleFields:fields)[field]||{};
 const titleDefault=!base.projectOnly&&((field==='名称'&&(step===0||step===1&&!preset))||
   (field==='副标题'&&!(preset&&slot===base.equipment)))?'定位年份':'';
 const nameMode=titleDefault&&(!nameSettings.mode||nameSettings.mode==='自动')?titleDefault:nameSettings.mode;
 const tierButton=(t:Tier)=><button key={t.equipment} data-equipment={t.equipment} aria-pressed={t.equipment===slot} onClick={()=>select(t.equipment)}><span>{projectName(t)}<SpecialProjectMark records={t.special}/></span><small>{t.year||'—'} · {groups.get(t.equipment)?.length||0} {uiText("款")}</small></button>;
 const directIcons=icons.filter(i=>/^(GFX_\w+|gfx\/[\w./-]+\.dds)$/.test(i.relative_path.replaceAll('\\','/')));
 const chosenIcon=icons.find(i=>i.icon_uid===fields.图片);
 const choices=(field==='图标'?directIcons:icons).filter(i=>i===chosenIcon||(i.relative_path+' '+(models.get(i.model_uid)?.name_zh||'')).toLowerCase().includes(iconSearch.toLowerCase()));
 const scope=JSON.stringify([key,sourceUid,modelResource?.model_uid]);
 const target=fromHost?undefined:modelResource&&models.get(modelResource.model_uid);
 const importTarget=target||models.get(sourceUid);
 const flagYear=sourceYear(state,target);
 const uid=target?.model_uid;
 const pinned=uid&&Object.hasOwn(draft['@highIcons']||{},uid)?draft['@highIcons'][uid]:target?.high_icon_png;
 const high=designer&&renders?.scope===scope?renders:undefined;
 const pinnedPrint=cfg.blueprintPicture==='high-model'&&cfg.highBlueprint;
 async function saveHigh(kind:ArtKind,image:HTMLCanvasElement){
   if(!uid||busy||locked||moving)throw Error(en?'Wait for the project to finish loading.':'请等待项目读取完成。');
   const alpha=kind==='blueprint'?await blueprintAlpha(image):undefined;
   flushSync(()=>{
     if(kind==='icon'){
       pinIcon(image);
       if(!automatic){
         const next:Row={...design,图标:ids.includes(model)?model:best};
         delete next.图片;
         tryIcon('');change({...cfg,设计器:next},key,true);
       }
     }
     else{
       const next:Row={...cfg,blueprintPicture:'high-model',highBlueprint:{uid,role,alpha}};
       delete next.contourModel;
       change(next,key,true);
       previewHigh('blueprint');
     }
   });
   await fileAction(project,'save');
 }
 const automatic=designer&&uid&&!direct&&iconChoice!==original&&(!iconId||iconId===model)&&!row(model).icon;
 const liveIcon=automatic&&temporary?.uid===uid?temporary?.url:undefined;
 const side=automatic&&target?.side_icon_png;
 const displayIcon=high?.icon||automatic&&pinned||side||liveIcon;
 function matchingArt(u:string){
   const m=models.get(row(u).model||u);
   const pin=m&&(Object.hasOwn(draft['@highIcons']||{},m.model_uid)?draft['@highIcons'][m.model_uid]:m.high_icon_png);
   const saved=!row(u).icon&&(pin||m?.side_icon_png);
   return saved?<ModelArt src={saved} flag={iconFlag(state,m)} high={!!pin}/>:<Art icon={iconOf(u)}/>;
 }
 function pinIcon(image?:HTMLCanvasElement){
   if(!uid)return;
   const png=image?nativeIconCanvas(image,artworkProfile(state,target,role).iconWidth).toDataURL():'';
   const pins={...draft['@highIcons'],[uid]:png};
   if(png===(target?.high_icon_png||''))delete pins[uid];
   change(pins,'@highIcons',true);
   previewHigh('icon');
 }
 function previewHigh(kind:ArtKind,image?:string){
   setRenders({...high,scope,[kind]:image});
 }
 function chooseIcon(id:string,local?:HTMLCanvasElement){
   if(local){previewHigh('icon',local.toDataURL());return}
   const next:Row={...design,图标:id==='host'?original:'图库'};
   if(next.图标==='图库')next.图片=id;else delete next.图片;
   tryIcon('');previewHigh('icon');
   change({...cfg,设计器:next},key,true);
 }
 function renderEditor(kind:ArtKind,current:boolean,close:()=>void){
   return <HighModel kind={kind} current={current?previewSource:undefined} {...artworkProfile(state,modelResource,role)}
    pin={target&&!target.pending_family?async image=>{await saveHigh(kind,image);close()}:undefined}
    apply={url=>{previewHigh(kind,url);close()}}/>;
 }
 const artContent=displayIcon?<ModelArt src={displayIcon} flag={iconFlag(state,target)} high={!!(high?.icon||pinned)} live={displayIcon===liveIcon}/>:<Art icon={icon}/>;
 const iconSource=high?.icon?(en?'Render preview':'渲染预览'):automatic&&pinned?(en?'High-poly export':'指定高模'):
   side?(en?'Saved side view':'已存侧视图'):liveIcon?(en?'Model render':'模型渲染'):
   direct?(en?'Existing icon':'选现有图标'):iconId&&icon?(en?'Model icon':'型号图标'):(en?'Host':'跟随宿主');
 const cardIcon=designer?<div className="gi-picture">{artContent}
   {iconId&&<small {...labelData(names.forModel(iconId),"图标名称")}><i className="gi-name-hint"/></small>}
 </div>:<button className="gi-picture" aria-label={uiText("编辑图标")} onClick={()=>editPreview('图标')}>
   {artContent}<small><span>{direct?uiText("独立图标"):iconId?cardName(iconId):uiText("宿主图标")}</span></small>
 </button>;
 const modelView=<div className="gi-scene" data-preview-uid={modelResource?.model_uid} data-via={libraryModel?'library':hostEntity?'host':model?'selection':'none'}>
   {alternatives.length>0&&<label className="gi-host-trial" title={poolHint}>
     <span>{en?'Preview only':'仅预览'}</span>
     <select aria-label={en?'Preview host candidate':'预览宿主候选'} value={inspecting} onChange={e=>setHostTrial(e.target.value)}>
       <option value="">{stageHost.models?hostLabel(stageHost):(en?'Choose a model':'选择候选模型')+' ('+alternatives.length+')'}</option>
       {alternatives.map(entity=><option key={entity} value={entity}>{trialLabel(entity)}</option>)}
     </select>
   </label>}
   {modelResource?<AssetPreview onSource={setPreviewSource} key={modelResource.model_uid} state={state} model={target?{...modelResource,high_icon_png:pinned}:modelResource} onIcon={(uid,url)=>setTemporary({uid,url})} roleHint={role} contourTarget={contourTarget}/>:<div className="gi-placeholder"><Box24Regular/>{fromHost?(hostArt.error||(hostPending?<><LoadingRing/> {uiText("正在查找宿主模型…")}</>:stageHost.models_tie?hostLabel(stageHost):uiText("宿主模型未解析"))):uiText("尚无候选型号")}</div>}
   {!designer&&<button title={fromHost?poolHint:undefined} onClick={()=>editPreview('模型')}><Edit16Regular/><span>{model?cardName(model):hostEntity?(en?'Research · ':'科研 · ')+(inspecting?trialLabel(inspecting):hostLabel(stageHost)):uiText("指定模型")}</span></button>}
 </div>;
 const fullTitle=<button className="gi-title" {...labelData(titleRef,titlePart)} title={names.info(titlePart)} disabled={designer&&(!sourceUid||dirty||busy)} onClick={()=>designer?source(sourceUid):editPreview('名称')}><span>{name()}</span><Edit16Regular/><i className="gi-name-hint"/></button>;
 const titleButton=fullTitle;
 const matrix=(field==='名称'||field==='副标题')&&<NameMatrix
    key={[key,step,field].join('/')} setLang={setLang} prefill={false} tier={tier} names={names} lang={lang} tag={tag} mode={subtitleFields.副标题?.mode} values={manual} write={writeName} tech={step===0}/>;
 const flags=['选模换图','选模换名','保护输入','覆盖原版型号名'];
 const defaultFlag=(flag:string)=>flag!=='保护输入';
 const policyKey=[data.host,'*',slot].join('/');
 const sharedPolicy=(draft[policyKey]??saved[policyKey])?.cross_names;
 const policyFlags=flags.slice(1);
 const pool=overflow?ids:Array.from(weights.keys());

 const showRow=(u:string)=><div key={u} data-binding={u} className={'gi-match'+(u===current?' is-current':'')}
    onClick={e=>{if(!(e.target as Element).closest('button'))simulate(u)}}>
    {waiting.includes(u)?<span/>:<button aria-label={uiText("设为默认")} title={uiText("设为默认型号")} aria-pressed={def===u} onClick={()=>{simulate(u);change({...cfg,默认:u});}}>{def===u?'★':'☆'}</button>}
    <button data-model={u} aria-pressed={current===u} title={names.info(6,names.forModel(u))} onClick={()=>simulate(u)}><span {...labelData(names.forModel(u),6)}>{cardName(u)}<i className="gi-name-hint"/></span>{waiting.includes(u)?<small data-preview-only>{en?'Preview only · unassigned':'仅预览 · 待关联科技'}</small>:<small data-auto-weight={weight(u)}>{uiText("自动权重")} {weight(u)}</small>}</button>
    <div className="gi-row-icon">{matchingArt(u)}{originBadge(u,true)}</div>
    <button data-source disabled={dirty||busy} title={dirty?uiText("请先保存配置"):uiText("打开模型管理中的源型号")} onClick={()=>source(u)}>{en?'Edit':'编辑'}<ArrowRight16Regular/></button>
 </div>;
 function simulate(u:string){
   tryModel(u);setCard(u);resetName(false);
   if(design.选模换图!==false)tryIcon(iconOf(u)?u:(simple?productionFields.图标||original:iconTrial||initial('图标')));
 }
 const pin=deployments.get(current)?.tech_choices?.[data.host]?.[role]||models.get(current)?.tech_choices?.[data.host]?.[role]||'';
 async function move(){
   const target=siblings.find(t=>t.equipment===binding);
   if(!target||target.projectOnly||!current||dirty||busy||moving)return;
   setMoving(true);
   const deployment=deployments.get(current);
   const choices=deployment?.tech_choices;
   const picks={...choices,[data!.host]:{...choices?.[data!.host],[role]:target.technology+'/'+binding}};
   try{
     if(!deployment)throw Error('当前国家未使用此型号');
     await onSave({...state,deployments:state.deployments.map(item=>item===deployment?{...item,tech_choices:picks}:item)});
     select(binding);setCard(current);tryModel(current);
   }catch(e){setError(String(e));}finally{setMoving(false);}
 }
 const bindingSource={tag,tier,simple,primary:def,ids:data.cardIds,icons,names,
    settings:{科技:researchFields,生产:{...(!designer?productionFields:cfg.生产),副标题:subtitleFields.副标题||(overrides[slot]?{mode:'text',...overrides[slot]}:undefined)},设计器:design},
    cards:pool.map(u=>{
       const m=models.get(u)!,custom=row(u),source=models.get(custom.model||u);
       const zh=custom.zh||m.linked_names?.[role]||m.name_zh||m.name_en||m.source_entity;
       const en=custom.en||m.name_en||zh;
       return {uid:u,id:data.cardIds[u],name:cardName(u),key:names.forModel(u).key,
          entity:source?.source_entity||source?.source_recipe?.entity||'未指定',
          icon:iconOf(u)?.relative_path?.replaceAll('\\','/')||original,weight:weight(u),iconWeight:iconWeight(u),
          input:{zh,en,key:custom.key}};
    })};
 const infoOpen=field==='定位详情'&&step===2;
 const infoPanel=infoOpen?<RoleInfo source={bindingSource} current={model} iconId={iconId} icon={icon}
    entity={modelResource?.source_entity||modelResource?.source_recipe?.entity||hostEntity||''}
    title={name()} subtitle={subtitle}
    actualIcon={iconId&&iconOf(iconId)?cardName(iconId):direct?uiText('独立图标'):uiText('沿用宿主')}
    actualModel={model?cardName(model):inspecting?(en?'Candidate preview':'候选试览'):hostEntity?uiText('沿用宿主'):uiText('无可用模型')}>
      <div className="gi-detail-art"><Art icon={icon}/></div>
 </RoleInfo>:null;
 const sidebar=infoOpen||field==='科技档位'||field==='联动规则';
 const controls=<>
   {['名称','副标题','描述'].includes(field)&&<>
     <details hidden={!advanced}><summary>{en?'Field details':'字段详情'}</summary><small>{diag}</small>
       <dl className="name-origin">
         <dt>{en?'Original':'原始值'}</dt><dd>{rawName?.value||'—'}</dd>
         <dt>{en?'Resolved key value':'当前键值'}</dt><dd>{part===1?researchText:part===3?productionText:part===4?subtitle:names.refs[part]?.value||'—'}</dd>
         <dt>{en?'Source':'来源'}</dt><dd>{rawName?.hit?.file||refKey||'—'}</dd>
       </dl></details>
     <label>{uiText("名称来源")}<select aria-label={uiText("名称来源")} value={nameMode||(step===2&&!blueprint?'自动':original)} onChange={e=>update({[field]:{...nameSettings,mode:e.target.value}})}>
       {titleDefault&&<option value="定位年份">{uiText("项目默认格式 ·")} {field==='副标题'?'Name4':step===0?'Name1':'Name3'}</option>}
       {titleDefault&&step===1&&field==='名称'&&<option value="跟随科研">{uiText("跟随科研名称 Name1")}</option>}
       <option value={original}>{uiText("沿用原版 / 宿主")}</option>{!titleDefault&&<option value="自动">{uiText("自动")}</option>}<option value="text">{uiText("自定义多语言")}</option><option value="key">{uiText("本地化键")}</option>
     </select></label>
     {titleDefault&&<small>{(field==='副标题'?followsType:step===1&&followsResearch)?uiText("跟随科研名称 Name1"):field==='副标题'?uiText("Name4 使用当前细分定位，同装备共用。"):step===0?uiText("Name1 按科技保存，所有国家和该科技的解锁项共用。"):uiText("Name3 按国家和装备保存，仅用于空白生产卡。")} {en?'Edit defaults in Export Mod → Names & display → Default name formats.':'在 Mod 导出 → 名称与显示 → 项目默认名称格式中编辑。'}</small>}
     {nameSettings.mode==='text'&&(['zh','en'] as const).map(k=><label key={k}>{k==='zh'?uiText("简体中文"):'English'}<input data-name={k} placeholder={advanced?diag:fieldText('Name'+part)} value={nameSettings[k]||''} onChange={e=>update({[field]:{...nameSettings,[k]:e.target.value}})}/></label>)}
     {nameSettings.mode==='key'&&<label>{uiText("本地化键")}<input placeholder={advanced?diag:fieldText('Name'+part)} value={nameSettings.key||''} onChange={e=>update({[field]:{...nameSettings,key:e.target.value}})}/></label>}
     <small hidden={!advanced}>{uiText("诊断编号不写入翻译。国家专名、预设和已保存设计可能优先。")}</small>
   </>}
   {['模型','图标','装备匹配'].includes(field)&&<>
     <label>{uiText(field)} {uiText("来源")}<select aria-label={uiText("资源来源")} value={step===1&&follows(field)?'跟随科研':fields[field]||(field==='模型'&&inheritsModel?'':step===2?best:original)} onChange={e=>update({[field]:e.target.value||undefined})}>
       {designer&&slot===base.equipment&&field==='模型'&&<option value="">{uiText("沿用生产卡模型")}</option>}
       {step===1&&<option value="跟随科研">{uiText("跟随科研")} {uiText(field)}</option>}
       <option value={original}>{uiText("沿用原版 / 宿主")}</option><option value={best}>{uiText("最高权重")}</option>{field==='图标'&&<option value="图库">{uiText("从图库独立指定")}</option>}{pool.map(common)}
     </select></label>
     {field==='图标'&&fields.图标==='图库'?<>
       <label>{uiText("搜索图标")}<input value={iconSearch} onChange={e=>findIcon(e.target.value)} placeholder={uiText("型号或图片路径")}/></label>
       <select aria-label={uiText("独立图标")} value={fields.图片||''} onChange={e=>update({图片:e.target.value})}><option value="">{uiText("选择图片")}</option>{choices.map(i=><option key={i.icon_uid} value={i.icon_uid}>{i.game_tag} · {i.relative_path.split('/').pop()}</option>)}</select>
       <div className="gi-swatch"><Art icon={chosenIcon}/></div>
       <small>{uiText("只用于当前页面的预览，不变更候选图标卡。")}</small>
     </>:field!=='模型'&&<div className="gi-swatch"><Art icon={field==='图标'?(step===1?productionArt:icon):iconOf(resolve(fields[field]||best))||hostArt.production}/></div>}
     {step===2&&field!=='装备匹配'&&fields[field]!=='图库'&&<label>{uiText("打开设计器时")} <select value={fields[field+'选中']?'选中':'预览'} onChange={e=>update({[field+'选中']:e.target.value==='选中'})}><option value="预览">{uiText("仅预览")}</option><option value="选中">{uiText("高亮选中卡片")}</option></select></label>}
     <Button disabled={!current||dirty||busy} onClick={()=>source(current)}>{uiText("在模型管理中编辑")}</Button>
   </>}
   {field==='默认型号'&&<label>{uiText("组内默认型号")}<select value={cfg.默认||''} onChange={e=>change({...cfg,默认:e.target.value})}><option value="">{uiText("沿用管理器排序")}</option>{ids.map(common)}</select></label>}
   {field==='联动规则'&&<div className="gi-links">
     <Button data-initial-model onClick={()=>inspect('模型')}>{uiText("初始模型")}</Button>
     <Button onClick={()=>inspect('图标')}>{uiText("初始图标")}</Button>
     {!simple&&<Button onClick={()=>inspect('装备匹配')}>{uiText("装备匹配")}</Button>}
   </div>}
   {field==='联动规则'&&<>
    {flags.map(flag=><label key={flag}><input type="checkbox" data-design-flag={flag} checked={fields[flag]??defaultFlag(flag)}
      onChange={e=>update({[flag]:e.target.checked})}/>{uiText(flag)}</label>)}
    <small>{en?'Disable name changes or overrides to preview the production name.':'关闭选模换名或覆盖原版型号名时，预览保留生产名称。手输保护需在游戏中验证。'}</small>
    <strong>{en?'026 · Shared name rules':'026 · 跨国名称规则'}</strong>
    <small>{en?'All recipients of this equipment need the same name rules. A shared copy takes priority in 026 only.':'同装备各接收国的三项名称规则必须一致。可将当前设置复制为 026 共用规则，单国 B 仍按各国配置。'}</small>
    {sharedPolicy&&<small data-shared-policy>{policyFlags.map(f=>f+' '+(sharedPolicy[f]?'✓':'×')).join(' · ')}</small>}
    <Button size="small" data-unify-names onClick={()=>change({cross_names:Object.fromEntries(policyFlags.map(f=>[f,fields[f]??defaultFlag(f)]))},policyKey,true)}>
      {en?'Copy current name rules for all recipients':'复制当前名称规则供各国共用'}
    </Button>
    {sharedPolicy&&<Button size="small" data-clear-names onClick={()=>change({},policyKey,true)}>{en?'Use national settings':'恢复按各国配置'}</Button>}
   </>}
   {field==='科技档位'&&candidates.length>0&&<label>{uiText("当前型号")}<select value={current} onChange={e=>{simulate(e.target.value);setBinding('')}}>{!current&&<option value="" disabled>{uiText("选择型号")}</option>}{candidates.map(common)}</select></label>}
   {field==='科技档位'&&<>
     <div className="gi-tier-list">{siblings.map(tierButton)}</div>
     {!!current&&!tier.projectOnly&&<>
       <label>{uiText("将型号关联到")}<select value={binding||(waiting.includes(current)?'':slot)} aria-label={uiText("将型号关联到")} onChange={e=>setBinding(e.target.value)}>{waiting.includes(current)&&<option value="" disabled>{en?'Choose a tier':'选择科技档位'}</option>}{siblings.filter(t=>!t.projectOnly).map(t=><option value={t.equipment} key={t.equipment}>{t.year} · has_tech = {t.technology}</option>)}</select></label>
       <small>{uiText("只更新")} {tag} {uiText("在本宿主、该定位下的科技选择。原档位的界面配置留在原处。")}{pin?uiText("当前已指定科技。"):''}</small>
       <Button disabled={!binding||slot===binding&&!waiting.includes(current)||dirty||busy} onClick={move}>{moving&&<LoadingRing/>}{moving?uiText("正在保存科技关联…"):uiText("保存科技关联")}</Button>
       {dirty&&<small>{uiText("请先保存界面配置。")}</small>}
     </>}
   </>}
 </>;
 const sourceHint=dirty?(en?'Save changes before opening the model':'请先保存配置，再打开源型号'):
   sourceUid?(en?'Open in Model Manager · ':'在模型管理中打开 · ')+cardName(sourceUid):(en?'No linked model':'当前定位没有关联型号');
 // Background follows the base chassis. A main picture belongs to the selected role.
 const theme=baseConfig.blueprintTheme||'host';
 function background(id:string){
   const original=id==='vanilla';
   const resource=original?hostArt.vanillaBackdrop:id==='host'?hostArt.backdrop:undefined;
   if(resource?.url)return <img className="gi-print-bg" data-art-origin={id} alt="" src={resource.url}/>;
   if(original&&!hostPending)return <small className="gi-background-missing">{en?'Base game background unavailable':'未找到游戏原版背景'}</small>;
   return null;
 }
 const picture=cfg.blueprintPicture||'host';
 const nativePicture=!high?.blueprint&&picture==='host'&&hostArt.blueprint?.url;
 // Host fallback must never read project icon overrides or the selected model.
 const contour=!high?.blueprint&&picture==='model-contour';
 const printArt=high?.blueprint||picture==='high-model'||contour?undefined:
   picture==='local'?{url:cfg.blueprintImage}:
   picture==='host'?(nativePicture?hostArt.blueprint:hostArt.production||hostArt.tech):
   picture==='production'?productionArt:picture==='icon'?(displayIcon?{url:displayIcon}:icon):icons.find(i=>i.icon_uid===picture);
 const highLabel=en?'Follow high-poly render':'跟随高模渲染';
 const contourLabel=en?'Auto-rendered icon (outlines)':'图标自动渲染（线框）';
 const contourSource=cfg.contourModel;
 const contourHint=contourSource===undefined?(en?'Select again to use the current model for Mod export':'重新选择可指定当前型号用于 Mod 导出'):
   !contourSource?(en?'Preview only. Select a project model for export.':'仅预览。要导出线框，请选项目型号后重新选择此项。'):
   !models.has(contourSource)?(en?'Source missing. Select the contour again.':'原型号已失效，请重新选择线框。'):
   contourSource===uid&&waiting.includes(model)?(en?'Link technology before exporting this blueprint':'请先关联科技档位，再导出此蓝图'):
   (en?'Mod blueprint · ':'Mod 蓝图 · ')+(models.get(contourSource)?.name_zh||contourSource)+
   (contourSource===uid?' · 508 × 248':en?' · Select again to use this model':' · 重新选择此项可换成当前型号');
 const hostTitle=nativePicture?uiText('宿主蓝图'):hostPending?uiText('读取宿主蓝图…'):
   printArt?(en?'No host blueprint. Showing the original host icon.':'宿主没有蓝图，显示宿主原图标'):
   (en?'No host artwork available':'宿主未提供蓝图或图标');
 const printTitle=high?.blueprint?(en?'High-poly preview':'高模预览'):
   picture==='high-model'?(pinnedPrint?highLabel:(en?'Open Artwork to save a Mod blueprint':'请在主图的高模渲染中保存为 Mod 蓝图')):
   contour?contourLabel:picture==='local'?(en?'Local image':'本地图片'):picture==='host'?hostTitle:uiText(picture==='icon'?'跟随设计器图标':picture==='production'?'跟随生产图标':printArt?.relative_path||'主图资源缺失');
 const setBlueprint=(keyName:'blueprintTheme'|'blueprintPicture',value:string,image?:HTMLCanvasElement)=>{
   const backdrop=keyName==='blueprintTheme';
   if(!backdrop&&high?.blueprint)previewHigh('blueprint');
   const next={...(backdrop?baseConfig:cfg)};
   const fileKey=backdrop?'blueprintBackground':'blueprintImage';
   if(image){next[fileKey]=image.toDataURL();value='local'}else delete next[fileKey];
   if(!backdrop){
     if(value==='model-contour')next.contourModel=uid||'';
     else delete next.contourModel;
   }
   if(value==='host')delete next[keyName];else next[keyName]=value;
   change(next,backdrop?[data.host,tag,base.equipment].join('/'):key,true);
 }
 const stageTools=<>
   <div className="gi-tools">
     {!designer&&<Button disabled={!current||dirty||busy} onClick={()=>source(current)}>{uiText("模型管理")}</Button>}
     <Button data-link-tech onClick={()=>inspect('科技档位')}>{uiText("关联科技")}</Button>
     <Button disabled={!Object.keys(cfg).length} onClick={()=>change({})}>{uiText("重置本档位")}</Button>
   </div>
   <p hidden={!advanced} className="gi-note">{uiText("配置预览 · 宿主原文与资源未解析时显示档位或占位图。保存后通过「Mod 导出」导出相应的联动数据，游戏效果需另行核对。")}</p>
 </>;
 const deploymentNotice=tier.projectOnly&&ids.length?<p className="gi-note">{en?'Direct project output. No ordinary technology is assigned.':'该型号按特殊项目直接产出的装备关联，不分配普通科技。'}</p>:tier.projectOnly?<p className="gi-note">{en?'Equipment year only. This project is excluded from regular technology assignment.':'年份为装备定义年份。该项目不参与普通科技自动分配。'}</p>:!ids.length&&<p className="gi-note">{uiText("此档位尚无部署型号。可以保存配置，有候选型号后才会随Mod 导出。")}</p>;
 return <>
 {nav&&createPortal(<div className="gi-nav" inert={moving||locked}>
   <Dropdown className="gi-country-picker" aria-label={uiText("接收国家")} positioning={selectPositioning}
     selectedOptions={[tag]} value={tag} button={{value:tag,children:<CountryIdentity tag={tag} project={state.project} year={flagYear}/>}}
     listbox={{className:'gi-country-options',style:{maxHeight:320,overflowY:'auto'}}}
     onOptionSelect={(_,d)=>{if(d.optionValue&&d.optionValue!==tag){setTag(d.optionValue);select(slot);search('')}}}>
     {tags.map(t=><Option key={t} data-gi-country={t} value={t} text={countryLabel(t,en?'en':'zh',state.project)}>
       <CountryIdentity tag={t} project={state.project} year={flagYear}/>
     </Option>)}
   </Dropdown>
   <Input contentBefore={<Search20Regular/>} placeholder={en?"Equipment, year or special project":"装备、年份、型号或特殊项目"} value={filter} onChange={(_,d)=>search(d.value)}/>
   <small>{data.host.toUpperCase()} · {matches.length} / {data.tiers.length} {en?'entries':'个档位'}</small>
   <TechnologyNavigation state={state} tiers={matches} current={active.equipment} groups={listed} searching={!!filter.trim()} select={id=>{select(id);go(0)}}/>
 </div>,nav)}
 <main ref={mainPane} onScroll={e=>{scroll.current[currentView]=e.currentTarget.scrollTop}} className="main gi" data-view-mode={currentView} data-advanced={advanced} data-slot={slot} onClickCapture={e=>{anchor.current=(e.target as Element).closest('button');}} data-project-dirty={dirty} data-project-busy={moving} inert={moving||locked}>
   <div className="pagehead"><div><Text size={700} weight="semibold">{uiText("游戏界面配置")}</Text><p>{tag}　/　{titleOf(tier)}　/　{tier.year}　·　{ids.length} {en&&ids.length===1?'shared model':uiText("款共享")}{waiting.length>0&&(' · '+waiting.length+(en?' awaiting assignment':' 款待关联'))}</p></div>
     <div className="actions">
       <select aria-label={uiText("预览语言")} value={lang} onChange={e=>setLang(e.target.value as 'zh'|'en')}><option value="zh">{uiText("简体中文")}</option><option value="en">English</option></select>
       <Button disabled={!dirty||busy||locked} onClick={()=>{setDraft({});clearTrial();}}>{uiText("撤销未保存")}</Button>
       <Button appearance="primary" disabled={!dirty||busy||locked} onClick={()=>void fileAction(project,'save')}>{uiText("保存配置")}</Button>
     </div>
   </div>
   {advanced&&<div className="view-switch" role="group" aria-label={en?'View':'视图'}>
     {(['preview','tree','source'] as const).map((id,i)=><button key={id} data-view={id} aria-pressed={currentView===id}
       onClick={()=>{focus('');setView(id)}}>{(en?['Preview','Field tree','Source']:['预览','字段树','源码'])[i]}</button>)}
   </div>}
   {error&&<p role="alert">{error}</p>}
   <div hidden={currentView==='preview'} className="gi-work">
   <FieldTree view={currentView} setView={setView} key={key+'/'+rev} tier={tier} native={data.native} names={names} tag={tag} language={lang} revision={rev}
      plugin={jump=><PluginFields source={bindingSource} rules={data.native.rules} jump={jump}/>}/>
   </div>
   <div className="gi-work gi-preview" hidden={currentView!=='preview'}>
   <div className="gi-stages">
     <button aria-pressed={!designer} onClick={()=>stageTo(0)}><Beaker20Regular/>{en?'Research':'科研'}</button>
     <button aria-pressed={designer} disabled={blocked} onClick={()=>stageTo(2)}><DesignIdeas20Regular/>{en?'Designer':'设计器'}</button>
   </div>
   {step!==2&&<div className="gi-research-split">
     <section className="card gi-tech" ref={treePane} aria-label={uiText("科技树")} tabIndex={0}><div className="gi-caption">{en?'Unlocks':'解锁档位'} · {uiText(tier.name)}</div>
       <div className="gi-nodes">{siblings.map(t=><button key={t.equipment} data-equipment={t.equipment} aria-pressed={slot===t.equipment} data-project-only={t.projectOnly||undefined} title={t.equipment} onClick={()=>select(t.equipment)}><strong>{t.year||'—'}<SpecialProjectMark records={t.special}/></strong><span>{projectName(t)}</span>{t.projectOnly&&<small>{t.equipment}</small>}</button>)}</div>
     </section>
     <section key={key} className="card gi-detail">{deploymentNotice}<div className="gi-caption"><span>{tier.projectOnly?(en?'Project details':'特殊项目详情'):(en?'Technology details':'科技详情')}<SpecialProjectMark records={tier.special}/></span> <small>{tier.year||'—'}</small></div>
       {!!tier.special?.length&&<small className="gi-project-source" data-special-source={tier.equipment}>{tier.special.some(p=>p.viaTech)?(en?'Special project technology · ':'特殊项目科技 · '):!tier.projectOnly&&(en?'Also unlocked by a project · ':'同时由特殊项目解锁 · ')}{projectList(tier)} · {tier.equipment}</small>}
       {titleButton}<div className="gi-hero">{cardIcon}{modelView}</div>
       <button className="gi-description" {...labelData(names.description,2)} onClick={()=>editPreview('描述')}><span>{name('描述')}</span><Edit16Regular/><i className="gi-name-hint"/></button>
       <div className="gi-caption">{tier.projectOnly?uiText("项目解锁"):uiText("科研解锁")} <small>{roots.length} {uiText("个基础装备 ·")} {sameTech.length} {uiText("个关联定位")}</small></div>
       {roots.length>1&&<div className="gi-unlocks">{roots.map(tierButton)}</div>}
       <section ref={unlockPane} className="gi-production" aria-label={uiText("科研解锁生产卡")}>
         <div className="gi-line">
           <button className="gi-picture" aria-label={uiText("编辑生产图标")} onClick={()=>editUnlock('图标')}>
             <Art icon={productionArt}/><small>{inheritProduction?uiText("跟随科研图标"):productionFields.图标==='图库'?uiText("独立图标"):productionIcon?cardName(productionIcon):uiText("宿主图标")}</small>
           </button>
           <div>
             <small>{preset?uiText("预设 ·")+preset.source:(simple?uiText("解锁装备"):uiText("自动解锁空底盘"))+(followsResearch?uiText("· 跟随科研名称"):'')}</small>
             <button className="gi-title" {...labelData(names.production,3)} title={names.info(3)} onClick={()=>editUnlock('名称')}><span>{productionText}</span><Edit16Regular/><i className="gi-name-hint"/></button>
             <button className="gi-subtitle" {...labelData(names.type,4)} onClick={()=>editUnlock('副标题')}><span>{subtitle}</span><Edit16Regular/><i className="gi-name-hint"/></button>
           </div>
           <Button data-design disabled={blocked} onClick={()=>stageTo(2)}>{simple?uiText("创建衍生型"):uiText("进入设计器")}<ArrowRight16Regular/></Button>
         </div>
         {preset&&<div className="gi-links"><small>{blocked?uiText("此记录不进入设计器"):uiText("正在预览项目预设")}</small>
           <button onClick={()=>{setProduction('');focus('')}}>{uiText("返回默认生产")}</button></div>}
         <div className="gi-unlocks">{sameTech.map(t=><button key={t.equipment} data-open-role={t.equipment} disabled={blocked} onClick={()=>{switchRole(t.equipment);go(2);}}>{titleOf(t)}<small>{groups.get(t.equipment)?.length||0} {uiText("款")}</small></button>)}</div>
         <details className="gi-disclosure">
           <summary data-production><BuildingFactory20Regular/>{en?'Production settings':'生产配置'}<small>{follows('模型')&&inheritProduction?uiText("跟随科研"):uiText("独立配置")}</small></summary>
           <div className="gi-links">
             <button data-production-model onClick={()=>editUnlock('模型')}>{follows('模型')?uiText("跟随科研模型"):uiText("生产模型")} · {productionModel?cardName(productionModel):hostLabel(productionHost)} <Edit16Regular/></button>
             <button onClick={()=>editUnlock('图标')}>{inheritProduction?uiText("跟随科研图标"):uiText("生产图标")} <Edit16Regular/></button>
           </div>
           <small>{uiText("保留宿主预设。图标和模型可分别指定或恢复跟随科研。")}</small>
         </details>
         <details className="gi-disclosure">
           <summary data-presets>{en?'Presets':'预设设计'}<small>{visiblePresets.length}</small></summary>
           <div className="gi-choices">
             <button aria-pressed={!preset} onClick={()=>{setProduction('');focus('');}}>{simple?uiText("研究后生产"):uiText("底盘 / 默认生产")}</button>
             {visiblePresets.map((p,i)=><button key={p.uid} aria-pressed={p===preset} onClick={()=>{setProduction(p.uid);focus('');}}>{renderText(p.fields.名称,'预设 '+(i+1))}</button>)}
             <button data-add-preset onClick={()=>{
                const uid=crypto.randomUUID();
                change({...cfg,presets:[...presets,{uid,fields:{...rawProduction},source:'项目预设'}]});setProduction(uid);focus('');
             }}>{uiText("＋ 预设")}</button>
           </div>
           {preset&&<div className="gi-links">
             {advanced&&<label>{uiText("来源")} <select value={preset.source} onChange={e=>change({...cfg,presets:presets.map(p=>p===preset?{...p,source:e.target.value}:p)})}>
              {['项目预设','历史设计','隐藏解锁','条件待核'].map(v=><option key={v}>{v}</option>)}
             </select></label>}
             <small>{uiText("仅项目记录，不自动新增游戏生产项")}</small>
             {preset.source==='项目预设'&&<button onClick={()=>{
                change({...cfg,生产:rawProduction,presets:presets.map(p=>p===preset?{...p,fields:cfg.生产||{}}:p)});setProduction('');focus('');
             }}>{uiText("与默认生产卡互换")}</button>}
             <button onClick={()=>{change({...cfg,presets:presets.filter(p=>p!==preset)});setProduction('');focus('');}}>{uiText("移除预设")}</button>
           </div>}
         </details>
       </section>
       {stageTools}
     </section>
   </div>}
   {step===2&&<div className="gi-design-split">
   <section className="card gi-designer" aria-label={en?'Equipment designer':'装备设计器'}>
     <div className="gi-caption"><strong>{simple?uiText("创建衍生型"):uiText("装备设计器")}</strong>
     <button data-back-production className="gi-back" onClick={()=>stageTo(1)}>‹ {advanced?(base.projectOnly?'':'has_tech = ')+base.technology:researchText}　/　{productionText} {uiText("· 科研解锁")}</button>
     {affected.length>1&&<label className="gi-roles" title={uiText("源型号的其他部署")}><select aria-label={uiText("型号部署")} value={tag+'/'+slot} onChange={e=>{
        const [country,id]=e.target.value.split('/');setTag(country);select(id);setCard(current);tryModel(current);search('');
     }}>{affected.map(([country,id])=><option key={country+'/'+id} value={country+'/'+id}>{country} · {id}</option>)}</select></label>}
     <div className="gi-designer-actions">
       <Button data-model-manager={sourceUid||''} appearance="subtle" disabled={!sourceUid||dirty||busy||locked||moving}
         title={sourceHint} onClick={()=>source(sourceUid)}>{en?'Model Manager':'模型管理'}<ArrowRight16Regular/></Button>
       <button data-rules onClick={()=>inspect('联动规则')}>{uiText("联动规则")} <Edit16Regular/></button>
       <button type="button" className="gi-role-toggle" aria-label={uiText("定位详情")} title={uiText("查看定位、图标与模型")} aria-expanded={infoOpen} onClick={()=>inspect(infoOpen?'':'定位详情')}>
         <svg width="19" height="19" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" aria-hidden="true"><circle cx="10" cy="10" r="8"/><path d="M10 9v5M10 5.8v.15"/></svg>
       </button></div></div>
     <div className="gi-design-fields">
     <div className="gi-model-heading">{titleButton}{sourceUid&&originBadge(sourceUid)}</div>
     <div className="gi-position-row">
     {sameTech.length>1&&<label className="gi-roles"><span className="gi-role-choice" {...labelData(names.position,5)}><select aria-label={uiText("当前定位")} value={slot} onChange={e=>switchRole(e.target.value)}>{sameTech.map(t=><option key={t.equipment} value={t.equipment}>{titleOf(t)} · {groups.get(t.equipment)?.length||0} {uiText("款")}</option>)}</select><i className="gi-name-hint"/></span></label>}
     </div>
     <div className="gi-icon-block">{cardIcon}
      <small className="gi-icon-source">{iconSource}</small>
      <ArtworkPicker kind="icon" caption={en?'Edit':'编辑'} label={uiText('编辑图标')}
       value={direct?icon?.icon_uid:iconChoice===original?'host':pinned?'high-model':'render'}
       items={[['host',en?'Host':'跟随宿主'],['render',en?'Render again':'重新渲染'],['high-model',en?'High-poly render':'高模渲染'],['import',en?'Import icon':'图标导入']]}
       choose={chooseIcon} icons={icons} models={models} preview={()=> <Art icon={hostPicture}/>}
       render={(current,close)=>renderEditor('icon',current,close)}
       clear={high?.icon||pinned?()=>high?.icon?previewHigh('icon'):pinIcon():undefined}
       upload={(saving,setSaving,close)=>
        <IconPanel state={state} model={{...(!importTarget?.pending_family?importTarget:undefined),game_tag:tag,archetype:role,year:tier.year}} busy={saving} setBusy={setSaving}
          onClose={close} onImported={(snapshot,report)=>{
           onIconImported(snapshot,report);
           const imported=snapshot.state.icons.find(i=>i.source_uid===report.source_uid);
           if(imported)chooseIcon(imported.icon_uid);
          }}/>}/>
     </div>
     </div>
     {waiting.includes(model)?<p className="gi-note">{en?'Preview only. Use Link technology to assign a tier before export.':'仅预览。该型号尚未确定科技档位，可在「关联科技」中指定。'}</p>:deploymentNotice}
     <div className="gi-design-art">
     <section className="gi-blueprint" aria-label={uiText("蓝图预览")}>
       <div className="gi-print-tools">
         <ArtworkPicker kind="background" label={uiText("蓝图背景")} caption={en?'Background':'背景'} value={theme}
           choose={(id,image)=>setBlueprint('blueprintTheme',id,image)}
           preview={id=><div className={'gi-print '+id}> {background(id)}
             <div className="gi-print-art">{high?.blueprint?<img src={high.blueprint} alt=""/>:pinnedPrint?<HighBlueprint alpha={pinnedPrint.alpha} label={printTitle}/>:printArt?<ResourceArt icon={printArt}/>:contour?<small>{contourLabel}</small>:null}</div>
           </div>}
           items={ [['host',en?'Host':'跟随宿主'],['vanilla',en?'Base game':'游戏原版'],['blue',en?'Grid':'蓝图网格'],['graphite',en?'Graphite':'石墨网格'],['plain',en?'Plain':'纯色背景']] }/>
         <ArtworkPicker kind="blueprint" label={uiText("蓝图主图")} caption={en?'Artwork':'主图'} value={picture}
           choose={(id,image)=>setBlueprint('blueprintPicture',id,image)} icons={icons} models={models}
           items={[['host',en?'Host':'跟随宿主'],['high-model',en?'High-poly render':'高模渲染'],['model-contour',contourLabel],
             ['icon',en?'Designer icon':'设计器图标'],['production',en?'Production icon':'生产图标']]}
           preview={id=>id==='model-contour'?<span>{contourLabel} · {target?.name_en||hostEntity||'—'}</span>:
            <Art icon={id==='production'?productionArt:id==='icon'?(displayIcon?{url:displayIcon}:icon):hostArt.blueprint||hostArt.production||hostArt.tech}/>}
           saved={!!cfg.highBlueprint} render={(current,close)=>renderEditor('blueprint',current,close)}
           clear={high?.blueprint||pinnedPrint?()=>{
             if(high?.blueprint)return previewHigh('blueprint');
             const next={...cfg};delete next.highBlueprint;delete next.blueprintPicture;change(next,key,true);
           }:undefined}/>
       </div>
       <div className={'gi-print '+theme+(role.includes('ship_hull')?' naval':'')}>
         {theme==='local'&&baseConfig.blueprintBackground&&<img className="gi-print-bg" alt="" src={baseConfig.blueprintBackground}/>}
         {background(theme)}
         <div ref={contour&&modelResource?setContourTarget:null} className={'gi-print-art'+(nativePicture?' native':'')} title={printTitle}>
           {high?.blueprint?<img data-high-image="blueprint" data-model-contour src={high.blueprint} alt={printTitle}/>:pinnedPrint?<HighBlueprint alpha={pinnedPrint.alpha} label={printTitle}/>:contour?(modelResource?null:<small>{en?'No model selected':'暂无可用模型'}</small>):printArt?<ResourceArt icon={printArt}/>:<small>{!advanced&&picture==='host'&&hostPending&&<LoadingRing/>} {printTitle}</small>}
         </div>
         <button data-blueprint data-type-name {...labelData(names.type,4)} title={names.info(4)} onClick={()=>inspect('副标题')}><span>{subtitle}</span><Edit16Regular/><i className="gi-name-hint"/></button>
       </div>
       {contour&&<small className="gi-print-info" data-contour-source={contourSource}>{contourHint}</small>}
       {!contour&&(advanced||picture==='host'&&!high?.blueprint&&!nativePicture&&printArt)&&<small className="gi-print-info">
         {picture==='host'&&hostPending&&<LoadingRing/>} {printTitle}{advanced&&' · '+[theme==='host'?hostArt.backdrop?.key:theme,printArt?.key||printArt?.icon_uid,'项目预览'].filter(Boolean).join(' · ')}
       </small>}
     </section>
     </div>
   </section>
   <div className="card gi-right">
   {modelView}
   {fromHost&&hostEntity&&<small title={poolHint} data-host-selection={inspecting?'candidate':stageHost.via}>{inheritsModel?(en?'Production · ':'生产卡 · '):(en?'Designer · ':'设计器 · ')}{inspecting?trialLabel(inspecting):hostLabel(stageHost)}</small>}
   <section className="gi-matching"  aria-label={en?'Model matching':'型号匹配'} tabIndex={0}>
     <div className="gi-caption">{en?'Model matching':'型号匹配'} <button onClick={()=>inspect('默认型号')}>{uiText("默认型号 ·")} {def?cardName(def):uiText("未指定")}</button></div>
     {pool.length>0&&<small>{uiText("此处显示当前分配，继承和动态范围合并后的权重见导出检查。")}</small>}
     {!!overflow&&<small role="alert">{overflow} · {uiText("同年代型号超过 100 款，请拆分装备或调整分配")}</small>}
     {pool.length||waiting.length?<div className="gi-table">
       <div className="gi-columns"><span>{uiText("默认")}</span><span>{uiText("型号名称")}</span><span>{uiText("图标")}</span><span data-short={uiText('编辑')}>{uiText("模型管理")}</span></div>
       {pool.map(showRow)}
       {waiting.map(showRow)}
     </div>:<small>{uiText("当前定位暂无部署，沿用宿主。不会借用同底盘其他定位的型号。")}</small>}
     {dirty&&<small>{uiText("保存配置后可打开源型号。")}</small>}
     {cfg.默认&&!ids.includes(cfg.默认)&&<p role="alert">{uiText("原默认型号已移出，请重设默认型号。")}</p>}
     {missing.length>0&&<small>{uiText("有")} {missing.length} {uiText("条型号绑定已移出此档，暂不参与导出。")}{missing.map(u=>models.get(u)?.name_zh||u).join('、')}</small>}
     {current&&row(current).model&&!ids.includes(row(current).model)&&<p role="alert">{uiText("所选模型已移出本定位，请重新指定。")}</p>}
     <div className="gi-links">
       <button onClick={clearTrial}>{uiText("恢复初始预览")}</button>
       {simple&&<button onClick={()=>{tryIcon(productionFields.图标||original);resetName(true);}}>{uiText("恢复生产图标与名称")}</button>}
     </div>
   {stageTools}
   </section>
   </div>
   </div>}

   </div>
 </main>
 {field&&visible&&(sidebar?<div className="editor-shell is-open gi-pane" inert={moving||locked}><SidebarResize editor/><aside className="editor">
   <div className="editor-head"><strong>{uiText(field)}</strong><Button appearance="subtle" className="editor-toggle" icon={<CloseEditorIcon/>} aria-label={uiText("关闭编辑")} onClick={()=>focus('')}/></div>
   <div className="editor-scroll gi-form" data-advanced={advanced}>{infoPanel||controls}</div>
 </aside></div>:<InlineEditor accessibleTitle={['名称','副标题','模型名称','描述'].includes(field)?fieldText('Name'+part):uiText(field)} anchor={anchor.current} title={['名称','副标题','模型名称','描述'].includes(field)?<FieldLabel id={'Name'+part}/>:uiText(field)} locked={moving||locked} close={()=>focus('')}>
    {controls}
    {matrix}
 </InlineEditor>)}
 </>;
}
