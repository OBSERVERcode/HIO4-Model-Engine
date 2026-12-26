import {FamilyNames} from './FamilyMembership';
import {ModelLayoutSwitch} from './ModelGallery';
import {useIllustratedImport} from './illustratedImport';
import {DraftTools,BulkEditor,type ImportPage} from './DraftTools';
import {useAdvanced} from './DisplayMode';
import IconFrame from './IconFrame';
import {t as uiText} from './i18n';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {useSpace,useSaveHandler} from './ProjectTabs';
import {ProjectActive,useProjectId} from './api';
import AssetWorkspace from './AssetWorkspace';
import {modelPositionResolver,type ModelView} from './modelPosition';
import {localizeMessage, t,uiName,uiLanguage} from './i18n';
import {variantNames} from './variantNames';
import {createPortal} from 'react-dom';
import CodeName from './CodeName';
import {groupFlagYear} from './flagYears';
import {CountryIdentity} from './CountryLanguage';
import {useContext,useEffect,useMemo,useState,useRef} from 'react';
import {Badge,Button,Checkbox,Field,Input,Text,Spinner,Switch} from '@fluentui/react-components';
import {Search24Regular,Save24Regular,Delete24Regular} from '@fluentui/react-icons';
import {useProjectBridge,clone,type Row,type Snapshot,type State} from './api';
import AssetPreview from './AssetPreview';
import ListPanel from './ListPanel';
import PathField from './PathField';
import Select from './SearchSelect';
import ModelHierarchy from './ModelHierarchy';
import {ModelLegend,modelMarks} from './ModelLegend';
import {preparationView,preparationFamilies} from './preparationView';
import {ComponentLibrary} from './SourceComponents';
import PhysicalLookup from './PhysicalLookup';
import {needsReview,tentative,conflict} from './classificationReview';
import FamilyRoutes from './FamilyRoutes';

type Draft={state:State;revision:number;catalog:Row|null;recheck_summary?:{resolved:number;total:number}};

function IconReview({items,uid,choose}:{items:Row[];uid:string;choose:(path:string)=>void}){
 const project=useProjectId();
 const [index,setIndex]=useState(-1);
 const [error,setError]=useState('');
 const item=items[index];
 // Ask the bridge for one image only when the user chooses to inspect it.
 return <details onToggle={e=>{if(!e.currentTarget.open)setIndex(-1);}}>
  <summary>{t('预览候选，不改变选择')}</summary>
  {items.map((o,i)=><button key={o.icon_path} type="button" title={o.icon_path}
   aria-pressed={index===i} onClick={()=>{setError('');setIndex(i);}}>
   {i+1} · {t(o.reason||o.stage||'登记')} · {o.icon_path.split('/').pop()}
  </button>)}
  {item&&<div style={{display:'grid',gap:6}}>
   {error===item.icon_path?<small>{t('图标图片预览失败')}</small>:<IconFrame className="candidate-icon"><img key={item.icon_path}
     src={'/api/preparation-icon?project='+encodeURIComponent(project)+'&uid='+encodeURIComponent(uid)+'&choice='+encodeURIComponent(item.icon_path)}
     onError={()=>setError(item.icon_path)} alt={item.icon_path}/></IconFrame>}
   <small>{item.icon_path}</small>
   <small>{item.entity} · {item.key||item.icon} {item.file&&<>{item.file} #{item.line}</>}</small>
   {item.fallback&&<small>{t('这张图来自装备或科技，可能是通用图标。')}</small>}
   <Button size="small" onClick={()=>choose(item.icon_path)}>{t('采用此图标')}</Button>
  </div>}
 </details>;
}
import {batchIcon as iconPath,batchIcons,unclassified,pendingByCountry} from './preparationView';
const labels:Record<string,string>={independent_entry:'默认独立型号',assembly:'原始挂接组合',attachment_choice:'attach 装配待选择'};
const evidenceLabels:Record<string,string>={
 mapping_priority:'按映射优先级补全',model_family:'型号族',source_host:'来源宿主反查',source_candidate:'原始候选',source_default:'来源默认分类',designation:'型号族',candidates:'现实候选',
 direct_equipment:'装备直接引用',registered_clone:'已登记的继承实体',registered_mesh:'已登记的同一网格',linked_mesh:'关联网格',linked_entity:'关联实体',sprite_link:'来源精灵登记',unit_need:'单位装备需求',attach_slots:'原始挂点',visual_level:'装备视觉等级',pool:'原始模型池',
 mesh_key:'网格类型键',entity_tag:'实体国家键（暂归）',source_key:'来源类型键',physical_model:'车体或机型标识',chassis_family:'同类底盘登记',asset_group:'来源文件分类',crew:'本国乘员与通用车体',shared_registration:'共用底盘或组合登记',
 chains:'命中链路',users:'使用国线索',scopes:'使用范围',country:'来源国建议',country_by:'来源国依据',
 role:'现实定位建议',role_by:'定位依据',numbers:'编号与国家',mesh:'有效网格',paint:'主要漫反射贴图',
 icon_scopes:'图标精灵范围',conflicts:'分类冲突',registration:'原始游戏定位',major:'军种',
 diffuse:'漫反射贴图',directory:'来源目录',number:'国家号段',asset:'实体声明文件',
 sprite:'单位或装备精灵',entity:'实体名称',equipment:'装备链路',sub_units:'模型池兵种'
};
export function Evidence({inventory,audit}:{inventory:Row;audit?:Row}){
 const label=(key:string)=>key==='source_needs'?t('来源部队装备需求'):t(evidenceLabels[key]||key);
 const c=inventory.classification;
 if(!c)return null;
 const entries=Object.entries(c).filter(([key,v])=>key!=='conflicts'&&(!Array.isArray(v)||v.length));
 return <details open={c.conflicts?true:undefined}><summary>{t('自动分类依据')}</summary>
   {entries.map(([key,value])=><div key={key} style={{overflowWrap:'anywhere'}}>{label(key)} · {
     key==='source_needs'?Object.entries(value as Row).map(([need,e])=>need+' → '+e.role+' · '+e.sprite+' · '+e.file+' ('+e.line+')').join(' / '):
     key==='chains'?(value as number[]).map(n=>t(audit?.chains[n-1]?.name||String(n))).join(' / '):
     key==='sprite_link'?[c.sprite_link.sprite,c.sprite_link.unit,c.sprite_link.file+' ('+c.sprite_link.line+')',c.sprite_link.need.join(' / ')].join(' · '):
     Array.isArray(value)?value.join(' / '):key.endsWith('_by')?label(String(value)):String(value)}</div>)}
   {Object.entries(c.conflicts||{}).map(([k,v])=><div className="validation" key={k}>{label('conflicts')} · {label(k)} · {(v as string[]).join(' / ')}</div>)}
   {Object.entries(inventory.culture_users||{}).map(([k,v])=><div key={k}>{k} · {(v as string[]).join(' / ')}</div>)}
   {[...(inventory.design_references||[]),...(inventory.auxiliary_refs||[])].map((r:Row,i)=><div key={i}>{r.kind||r.chain} · {r.file} ({r.line})</div>)}
 </details>;
}
export default function Preparation({workspace,catalogView,setCatalogView,path,setPath,main,onMerged,onState,countryFilter,majorFilter}: {workspace?:ImportPage;catalogView:ModelView;setCatalogView:(view:ModelView)=>void;path:string;setPath:(path:string)=>void;main:Snapshot;onMerged:()=>Promise<void>;onState:(state:State)=>void;countryFilter:string;majorFilter:string}){
 const advanced=useAdvanced();
 const projectId=useProjectId();
 const illustrated=useIllustratedImport();
 const [bulk,setBulk]=useState(false);
 const {tabs,markSaved}=useSpace();
 const batch=tabs.items.find(x=>x.id===projectId);
 const owner=tabs.items.find(x=>x.kind!=='batch'&&x.id===(batch?.kind==='batch'?batch.origin:projectId));
 const target=owner?.id;
 const [keep,setKeep]=useState(true),[copyAssets,setCopyAssets]=useState(false);
 const [mode,setMode]=useState<'units'|'models'|'icons'>('units');
 const [scope,setScope]=useState<'new'|'strict'|'all'>('new');
 const [dependencies,setDependencies]=useState<string[]>([]);
 const [batchAuthor,setBatchAuthor]=useState('');
 const bridge=useProjectBridge();
 const[draft,setDraft]=useState<Draft|null>(null),[selected,setSelected]=useState<string|null>(null);
 const savedDraft=useRef<Draft|null>(null),editStart=useRef<Draft|null>(null);
 const[deleteTarget,setDeleteTarget]=useState<{family?:string;model?:string;name:string}|null>(null);
 function acceptDraft(value:Draft){
  if(!workspace&&!value.state.models.length&&value.catalog?.resources)setMode(value.catalog.resources.entries.some((e:Row)=>!['image','spritetype'].includes(e.kind))?'models':'icons');
  if(!value.catalog){
    const inputs=value.state.project.batch_inputs||blank;
    setScope(inputs.appearanceScope||'new');
    setGameEntity(inputs.gameEntity||"");setPath(inputs.path);setDependencies(inputs.dependencies);setFileMode(inputs.fileMode);setFileText(inputs.fileText);setGame(inputs.game);
  }
  setDraft(value);savedDraft.current=value;editStart.current=value;}
 const[joinFamily,setJoinFamily]=useState<string|null>(null),[joinModel,setJoinModel]=useState('');
 const[confirmClear,setConfirmClear]=useState(false);
 const[fileMode,setFileMode]=useState(false),[fileText,setFileText]=useState('');
 const[game,setGame]=useState(main.state.project.game_root||'');
 const [gameEntity,setGameEntity]=useState('');
 const form={path,fileMode,fileText,dependencies,game,...gameEntity&&{gameEntity},...scope!=='new'&&{appearanceScope:scope}};
 const blank={path:'',fileMode:false,fileText:'',dependencies:[],game:main.state.project.game_root||''};
 const formChanged=!workspace&&!draft?.catalog&&JSON.stringify(form)!==JSON.stringify(savedDraft.current?.state.project.batch_inputs||blank);
 const modelsChanged=useMemo(()=>!!draft&&draft!==savedDraft.current&&JSON.stringify(draft.state.models)!==JSON.stringify(savedDraft.current?.state.models),[draft]);
 const[kind,setKind]=useState('all'),[search,setSearch]=useState('');
 const[busy,setBusy]=useState(''),[error,setError]=useState(''),[notice,setNotice]=useState('');
 async function run(label:string,task:()=>Promise<void>){setBusy(label);setError('');setNotice('');try{await task();}catch(e){setError(String(e instanceof Error?e.message:e));}finally{setBusy('');}}
 const active=useContext(ProjectActive);
 useEffect(()=>{
  if(!active)return;
  const previous=savedDraft.current;
  if(previous&&(!target||target===projectId))return;
  let live=true;
  setBusy('读取导入草稿');
  void bridge<Draft>('preparation_load').then(next=>{
   if(!live||previous!==savedDraft.current)return;
   if(!previous){acceptDraft(next);return;}
   if(next.revision!==previous.revision)throw Error(t('预备导入已变化，请刷新后重试'));
   // Retain only local edits over the freshly bound rows, including undo state.
   const original=new Map(previous.state.models.map(m=>[m.model_uid,m]));
   const rebase=(current:Draft|null)=>{
    if(!current||current===previous)return next;
    const local=new Map(current.state.models.map(m=>[m.model_uid,m]));
    const models=next.state.models.map(row=>{
     const before=original.get(row.model_uid),edited=local.get(row.model_uid);
     if(!before||!edited||before===edited)return row;
     const merged={...row};
     for(const key of new Set([...Object.keys(before),...Object.keys(edited)])){
      if(JSON.stringify(before[key])===JSON.stringify(edited[key]))continue;
      if(key in edited)merged[key]=edited[key];else delete merged[key];
     }
     return merged;
    });
    const project={...next.state.project,preparation_hidden_families:current.state.project.preparation_hidden_families};
    return {...current,state:{...next.state,models,project}};
   };
   savedDraft.current=next;
   editStart.current=rebase(editStart.current);
   setDraft(rebase);
  }).catch(e=>{if(live)setError(String(e.message||e));}).finally(()=>{if(live)setBusy('');});
  return ()=>{live=false;};
 },[active,bridge,main.state.project.project_uid,projectId,target]);
 const view=useMemo(()=>{
   if(!draft)return null;
   const result=preparationView(draft.state,main.state);
   if(workspace){
     const known=new Set(result.families.map(f=>f.family_uid));
     for(const m of result.models){
       if(m.deleted||!m.pending_family)continue;
       if(!m.family_uid)m.family_uid=m.pending_family.family_uid;
       if(!known.has(m.family_uid)){
         known.add(m.family_uid);
         result.families.push({...m.pending_family,family_uid:m.family_uid,name_en:m.name_en,name_zh:m.name_zh});
       }
     }
   }
   return result;
 },[draft?.state,main.state,!!workspace]);
 const resolve=useMemo(()=>view?modelPositionResolver(view,catalogView):undefined,[view,catalogView]);
 useEffect(()=>{if(view)onState(view);},[view,onState]);
 useSaveHandler('draft',async copy=>{
   if(!draft||busy)throw Error(t('请等待项目读取完成'));
   const revision=main.state.project.revision;
   if(!formChanged&&!modelsChanged&&!batchAuthor.trim()){
    if(!copy)await bridge('check_saved',{revision});
    return copy?{revision}:true;
   }
   if(copy)return {revision,batch:{state:editableDraft(),preparation_revision:draft.revision}};
   await persist();
   return true;
 });
 if(!draft||!view||!resolve)return error?<div role="alert">{error}</div>:<Spinner size="small" label={t("正在读取批量导入…")}/>;
 const chosen=draft.state.models.filter(m=>!m.deleted&&m.import_selected).length;
 const inventory=draft.catalog?.resources;
 const resourceMode=(!workspace||advanced)&&!!inventory&&mode!=='units';
 const unitCount=draft.state.models.filter(m=>!m.deleted).length;
 const editorHost=document.getElementById('preparation-editor-host-'+projectId);
 const state=draft.state,families=preparationFamilies(state,main.state),model=state.models.find(m=>m.model_uid===selected),family=families.find(f=>f.family_uid===(model?.target_family_uid||model?.pending_family?.family_uid))||model?.pending_family;
 const inv=model?.source_inventory;
 const sources:Row[]=inv?[inv,...(inv.registration_group?.decision?inv.aliases||[]:[])]:[];
 const sourceRoutes=sources.flatMap(source=>(source.original_routes||[]).map((r:Row)=>({
   ...r,source,index:source===inv?r.index:source.entity+':'+r.index,local:r.index
 })));
 const choices:Row=draft.catalog?.icon_choices||{};
 const used=new Set(state.models.filter(m=>!m.deleted).flatMap(batchIcons));
 const remaining=Object.keys(choices).filter(p=>!choices[p].dependency&&!used.has(p));
 const relation=model?.source_inventory.relation;
 const review=inv?.review_candidates;
 const candidates:Row[]=(review?.icons??relation?.options??[]).slice(0,6);
 const names:Row[]=review?.labels??relation?.labels?.slice(0,6)??[];
 const hints:Row[]=review?.variables??[];
 const picked=model&&iconPath(model);
 const current=candidates.find(o=>o.icon_path===picked);
 const variant=model?.family_mode==='existing'||!!model?.target_family_uid;
 function useName(field:string,value:string){
   if(!variant)patchModel({[field]:value,pending_family:{...model!.pending_family,[field]:value}});
 }
 const discoveredPositions:Row[]=draft.catalog?.named_position_candidates||[];
 const dependencyIssues:Row[]=draft.catalog?.dependency_issues||[];
 const familyIndex=new Map(families.map(f=>[f.family_uid,f]));
 const countryIndex=new Map(state.countries.map(c=>[c.country_uid,c]));
 function assigned(m:Row){
   return !unclassified(m)&&!!m.pending_family?.country_uid&&!!m.pending_family?.first_service_year
    &&(!m.reality_candidates?.length||!!m.reality_role||m.routes_unlocked);
 }
 const positions=new Map(view.models.map(m=>[m.model_uid,resolve(familyIndex.get(m.family_uid)||m.pending_family,m)]));
 const position=(m:Row)=>positions.get(m.model_uid)!;
 const pending=(m:Row)=>!m.family_uid||position(m).unclassified;
 const rows=view.models.filter(m=>{const f=familyIndex.get(m.family_uid)||m.pending_family,c=countryIndex.get(f?.country_uid);return !m.deleted&&(countryFilter==='all'||c?.source_tag===countryFilter)&&(majorFilter==='all'||(majorFilter==='X'?pending(m):majorFilter==='unmapped'?position(m).unmapped:!pending(m)&&position(m).major_class===majorFilter))&&(kind==='all'||(kind==='picked'?m.import_selected:kind==='blocked'?!ready(m):kind==='knowledge'?!!m.classification_record?.knowledge:kind==='exceptions'?needsReview(m):kind==='tentative'?tentative(m):kind==='conflict'?conflict(m):kind==='unmapped'?position(m).unmapped:kind==='pending'?pending(m):kind==='no-icon'?!batchIcons(m).length:kind==='mapped'?assigned(m):kind==='review'?!assigned(m):kind==='registered'?!!m.source_inventory.paths?.length:kind==='unregistered'?!m.source_inventory.paths?.length:m.source_inventory.category===kind))&&`${m.name_en} ${m.name_zh} ${m.source_entity} ${position(m).label} ${position(m).middleLabel} ${position(m).route?.archetype||''} ${search?m.source_inventory?.aliases?.map((a:Row)=>a.entity).join(' ')||'':''} ${m.source_inventory?.plugin_card?.equipment||''} ${batchIcons(m).join(' ')}`.toLowerCase().includes(search.toLowerCase());});
 const visibleIds=new Set(rows.map(m=>m.model_uid));
 function joinTarget(id:string,uid=selected){const next=clone(draft!);const m=next.state.models.find(m=>m.model_uid===uid)!;const f=families.find(f=>f.family_uid===id);if(f)Object.assign(m,variantNames(m,f));m.target_family_uid=id;m.family_mode='existing';m.is_base=false;setDraft(next);}
 const hasFamilyMembers=state.models.some(m=>!m.deleted&&m.target_family_uid===model?.pending_family?.family_uid);
 const joinChoices=families.filter(f=>f._base_uid!==selected&&!hasFamilyMembers);


 function patchModel(patch:Row){const next=clone(draft!);Object.assign(next.state.models.find(m=>m.model_uid===selected)!,patch);setDraft(next);}
 function patchFamily(patch:Row){const next=clone(draft!);Object.assign(next.state.models.find(m=>m.model_uid===selected)!.pending_family,patch);setDraft(next);}
 function editableDraft():State{
  const state=draft!.state;
  // The kernel restores scan evidence from the saved catalogue.
  return {...state,project:{...state.project,batch_inputs:draft!.catalog?undefined:form},models:state.models.map(m=>({...m,author:m.author?.trim()||batchAuthor.trim(),source_inventory:undefined}))};
 }
 async function persist(fillMissing=false){
  const result=await bridge<Draft>('preparation_save',{fill_missing_roles:fillMissing,state:editableDraft(),preparation_revision:draft!.revision});
  acceptDraft(result);setBatchAuthor('');return result;
 }
 function ready(m:Row){
  return !m.deleted&&m.source_inventory.status==='resolved'&&!['dependency','pending','children'].includes(m.attach_import_mode);
 }
 function selectReady(filtered:boolean){
  const next=clone(draft!);
  for(const m of next.state.models){
   if(filtered&&!visibleIds.has(m.model_uid))continue;
   if(ready(m)&&(!m.source_inventory.requires_attach_choice||m.attach_import_mode==='whole'))m.import_selected=true;
   else if(!ready(m))m.import_selected=false;
  }
  setDraft(next);
 }
 function pickRow(id:string,checked:boolean){
  if(busy)return;
  const next=clone(draft!);
  const m=next.state.models.find(m=>m.model_uid===id)!;
  if(checked&&!ready(m)){
   openEditor(id);setError(t('请先核对资源与挂载关系'));return;
  }
  m.import_selected=checked;setDraft(next);
 }
 function addToProject(only?:string){
  if(busy)return;
  void run('加入项目',async()=>{
   if(!target)throw Error(t('所属管理项目不可用'));
   // A previous transfer is already in the working DB. Protect unsaved editor state separately.
   if(target!==projectId&&document.getElementById('session-'+target)?.querySelector('[data-project-editing="true"],[data-project-dirty="true"]:not(.shell),[data-project-busy="true"],[data-panel-save]'))
     throw Error(t('请先保存目标项目中的编辑或等待任务完成'));
   const models:Row[]=editableDraft().models.filter(m=>!m.deleted&&(only?m.model_uid===only:m.import_selected)).map(m=>({...m,import_selected:true}));
   if(models.some(m=>m.attach_import_mode==='pending'||m.attach_import_mode==='dependency'||state.models.find(row=>row.model_uid===m.model_uid)?.source_inventory.status!=='resolved'))throw Error(t('请先核对资源与挂载关系'));
   if(workspace){
     const saved=await persist();
     const project_uid=main.state.project.project_uid;
     const result=await illustrated.run('batch_import',{project_uid,revision:main.state.project.revision,
       preparation_revision:saved.revision,staged_ids:models.map(m=>m.model_uid),keep_position:keep,copy_assets:copyAssets},
       saved.state.project.batch_flags??main.state.project.icon_flags);
     const {report,snapshot}=result;
     if(!report.added)throw Error(report.blocked?.[0]?.reason||t('没有可添加的新型号'));
     workspace.imported(snapshot,report);
     setSelected(null);setSearch('');setKind('all');
     await bridge('batch_complete',{project_uid,preparation_revision:saved.revision,ids:report.model_ids});
     acceptDraft(await bridge<Draft>('preparation_load'));
     setNotice(t('已导入 {0} 个型号',report.added));
     return;
   }
   const version=target===projectId?{target_uid:main.state.project.project_uid,target_revision:main.state.project.revision}
      :await bridge('target_revision',{target_id:target});
   const result=await bridge('transfer_preparation',{...version,target_id:target,keep_position:keep,copy_assets:copyAssets,
      revision:main.state.project.revision,preparation_revision:draft!.revision,state:{models}});
   if(target===projectId)await onMerged();
   else window.dispatchEvent(new Event('project-imported-'+target));
   const next=clone(draft!);
   const imported=new Set(models.map(m=>m.model_uid));
   next.state.models.forEach(m=>{if(imported.has(m.model_uid))m.import_selected=false;});
   setDraft(next);setSelected(null);setNotice(t('已加入 {0} 个型号，绑定 {1} 个图标，跳过 {2} 个重复型号',result.merged,result.icons_bound,models.length-result.merged));
  });
 }
 function openEditor(id:string){if(id!==selected)editStart.current=draft;setDeleteTarget(null);setSelected(id);}
 function cancelEdit(){
   const before=editStart.current?.state.models.find(m=>m.model_uid===selected);
   if(before&&draft){
     const next=clone(draft);
     next.state.models=next.state.models.map(m=>m.model_uid===selected?clone(before):m);
     setDraft(next);
   }setSelected(null);setDeleteTarget(null);setError('');setNotice(uiText("已取消本次编辑，未修改源文件"));}
 function cancelAll(){if(savedDraft.current)setDraft(clone(savedDraft.current));setSelected(null);setDeleteTarget(null);setConfirmClear(false);setBatchAuthor("");setError('');setNotice(uiText("已恢复到上次保存的导入草稿"));}
 function removePending(){
  if(!deleteTarget)return;
  const next=clone(draft!),ids=new Set(next.state.models.filter(m=>!m.deleted&&(deleteTarget.family?(m.target_family_uid||m.pending_family?.family_uid)===deleteTarget.family:m.model_uid===deleteTarget.model)).map(m=>m.model_uid));
  const user=next.state.models.find(m=>!m.deleted&&!ids.has(m.model_uid)&&ids.has(m.reuse_model_uid));
  if(user){setError(`无法删除：${uiName(user)} 正在完整复用此型号，请先修改复用关系`);setDeleteTarget(null);return;}
  if(deleteTarget.family)next.state.project.preparation_hidden_families=[...(next.state.project.preparation_hidden_families||[]),deleteTarget.family];
  next.state.models.filter(m=>ids.has(m.model_uid)).forEach(m=>{m.deleted=true;m.import_selected=false;m.enabled=false;});
  
  setDraft(next);setSelected(null);setDeleteTarget(null);setNotice(`已移除 ${ids.size} 个待导入型号，点击“保存导入草稿”保留，或“取消修改”恢复。源文件及宿主的源依赖不受影响。`);
 }
 function pickGroup(items:Row[],checked?:boolean){
   if(busy)return;
   const ids=new Set(items.map(m=>m.model_uid));
   const next=clone(draft!);
   for(const m of next.state.models)if(ids.has(m.model_uid))m.import_selected=ready(m)&&(checked??!m.import_selected);
   setDraft(next);
 }
 const selectedPending=state.models.some(m=>!m.deleted&&m.model_uid===selected);
 const showHierarchy=rows.some(m=>!!m.route_uid)||view.families.length>0;
 return <>
   <div className="pagehead" data-project-busy={!!busy} data-has-content={!!inventory||unitCount>0}
    data-batch-empty={!busy&&!draft.catalog&&!unitCount&&!batchAuthor.trim()&&JSON.stringify(form)===JSON.stringify(blank)} data-project-dirty={!!batchAuthor.trim()||formChanged||modelsChanged}><div><div className="management-heading"><Text size={700} weight="semibold">{t("批量导入")}</Text><span className="country-context">{countryFilter==='unmatched'?<CodeName code="—" name={t("未匹配定位")}/>:<CountryIdentity tag={countryFilter} project={state.project} year={groupFlagYear(rows,selected,familyIndex)}/>}</span></div>{!workspace&&<p>{t("旧版草稿仅供恢复。新导入请在模型管理中操作。")}</p>}</div><div className="actions model-actions">
    {workspace&&<>
      <Button disabled={!!busy} data-return-models onClick={()=>{if(modelsChanged)setError(t("请先保存或取消当前修改"));else workspace.exit();}}>{t("模型管理")}</Button>
      <Button disabled={!!busy||modelsChanged} data-add-saved onClick={workspace.saved}>{t("添加现有项目数据")}</Button>
      {!state.models.length&&<Button appearance="primary" data-scan-source disabled={!!busy} onClick={()=>workspace.scan()}>{t("扫描来源")}</Button>}
    </>}
    {(!workspace||advanced)&&state.models.some(m=>!m.deleted&&unclassified(m)&&m.reference_game_positions?.length)&&
     <Button disabled={!!busy||!!selected} data-fill-roles title={t('按当前映射补全整批未分类型号，保存草稿并保留原始登记。')}
      onClick={()=>void run(t('补全未分类并保存草稿'),async()=>{
       const result=await persist(true);
       if(!workspace)await markSaved(projectId);
       const pending=(s:State)=>s.models.filter(m=>!m.deleted&&unclassified(m)).length;
       setNotice(t('已补全 {0} 个型号，仍有 {1} 个未分类。',pending(state)-pending(result.state),pending(result.state)));
      })}>{t('补全未分类并保存草稿')}</Button>}
    {(!workspace||!!state.models.length)&&<Button disabled={!!busy||(!state.models.length&&!inventory)} onClick={()=>setConfirmClear(true)}>{t("取消导入")}</Button>}</div></div>
   {busy&&<Spinner label={illustrated.progress||localizeMessage(busy)}/>} {error&&<div role="alert" className="validation">{localizeMessage(error)}</div>}{notice&&<Text>{localizeMessage(notice)}</Text>}
   {!!dependencyIssues.length&&<details className="card"><summary>{t("来源依赖待核对")}</summary>
     <ul>{dependencyIssues.map(item=><li key={item.name}>{item.name} · {item.status}</li>)}</ul>
   </details>}
   {state.models.length>0&&discoveredPositions.length>0&&<details className="card"><summary>{t("发现")}{" "}{discoveredPositions.length}{" "}{t("个来源装备定位")}</summary><Text>{t("在游戏定位中新增具体定位，再通过新增链路登记下列装备族。")}</Text><ul>{discoveredPositions.map(item=><li key={item.archetype}><code>{item.archetype}</code> · {item.issue||t("具名生成字段齐备")}</li>)}</ul></details>}
   {!state.models.length&&!inventory?workspace?<div className="batch-start"><strong>{t("选择模型来源")}</strong><span>{t("扫描后可在批量导入页勾选和编辑。")}</span><div className="actions">{[['folder','目录 / ZIP'],['files','指定文件'],['game','游戏本体']].map(([mode,label])=><Button key={mode} onClick={()=>workspace.scan(mode)}>{t(label)}</Button>)}</div><small>{t("所属项目")} · {main.state.project.name}</small></div>:<div className="card asset-fields">
     <Text>{t('此旧草稿没有待导入型号。请从左侧导航进入批量导入。')}</Text>
     {path&&<code>{path}</code>}{fileText&&<pre>{fileText}</pre>}
   </div>:<>
   {confirmClear&&<><Text>{t("取消本批导入并清理未被主项目引用的导入副本，返回初始页面。原始资源和已合并内容保留。")}</Text><Button onClick={()=>void run("清空导入草稿",async()=>{acceptDraft(await bridge<Draft>("preparation_clear",{preparation_revision:draft.revision}));setSelected(null);setConfirmClear(false);setMode("units");setDependencies([]);setSearch("");setPath("");setFileText("");setBatchAuthor("");setKind("all");setDeleteTarget(null);})}>{t("确认取消导入")}</Button><Button onClick={()=>setConfirmClear(false)}>{t("继续编辑")}</Button></>}
   {joinFamily&&<div className="card asset-fields"><Field label={t("选择要加入该家族的待导入型号")}><Select value={joinModel} onChange={e=>setJoinModel(e.target.value)}><option value="">{t("选择本批型号")}</option>{state.models.filter(m=>!m.deleted&&m.pending_family?.family_uid!==joinFamily&&!state.models.some(x=>!x.deleted&&x.target_family_uid===m.pending_family?.family_uid)).map(m=><option key={m.model_uid} value={m.model_uid}>{uiName(m)}</option>)}</Select></Field><div className="actions"><Button disabled={!joinModel} onClick={()=>{joinTarget(joinFamily,joinModel);openEditor(joinModel);setJoinFamily(null);}}>{t("加入家族")}</Button><Button onClick={()=>setJoinFamily(null)}>{t("取消")}</Button></div></div>}
   {deleteTarget&&<div role="alert" className="card"><Text>{t("从导入草稿移除")}{deleteTarget.family?t("家族及其全部型号"):t("型号")}：{deleteTarget.name}{t("？仅移除待导入条目，不删除源文件；这里只移除本批待导入型号，主项目型号不受影响。保存前可取消修改恢复。")}</Text><Button disabled={!!busy} onClick={removePending}>{t("确认删除")}</Button><Button disabled={!!busy} onClick={()=>setDeleteTarget(null)}>{t("取消删除")}</Button></div>}
   {workspace&&!!state.models.length&&<details className="batch-evidence"><summary>{t("扫描结果")} · {state.sources[0]?.name} · {unitCount}{state.models.some(m=>!m.deleted&&!ready(m))&&' · '+t('资源阻断')+' '+state.models.filter(m=>!m.deleted&&!ready(m)).length}{!!workspace.summary?.duplicates&&" · "+t("已跳过重复")+" "+workspace.summary.duplicates}</summary><div className="batch-summary">{t("自动去重")} · {draft.catalog?.duplicates||0}　{t("资源不完整")} · {state.models.filter(m=>!ready(m)).length}　{t("未分类")} · {view.models.filter(pending).length}{draft.catalog?.physical_index&&<PhysicalLookup catalog={draft.catalog} state={state} locate={id=>{setMode("units");openEditor(id);}}/>}<ComponentLibrary state={state}/></div></details>}
   {!workspace&&inventory&&draft.catalog?.appearance_filter&&<div className="batch-summary">
     <strong>{draft.catalog.appearance_filter.mode==='strict'?t("排除使用原版或 DLC 网格的模型"):
       draft.catalog.appearance_filter.mode==='new'?t("仅新增外观"):
       draft.catalog.appearance_filter.mode==='all'?t("全部登记（含官方模型）"):t("未连接游戏，未比对官方外观")}</strong>
     {!!draft.catalog.appearance_filter.stamp&&<>
       <span>{t("已排除")} · {draft.catalog.appearance_filter.excluded}</span>
       <span>{t("官方内容包")} · {draft.catalog.appearance_filter.packages}</span>
       <span>{t("待核对外观")} · {draft.catalog.appearance_filter.reasons.review||0}</span>
       <small>{t("在文件反查中查看已排除的登记和来源。")}</small>
     </>}
   </div>}
   {inventory&&(!workspace||advanced)&&<div className="import-modes" role="group" aria-label={t('扫描结果')}>
     {(['units','models','icons'] as const).map(k=><Button size="small" key={k} data-import-mode={k} aria-pressed={mode===k}
       appearance={mode===k?'primary':'subtle'} disabled={!!busy} onClick={()=>{setMode(k);setSelected(null);}}>
       {k==='units'?t('装备型号'):k==='models'?t('模型资源'):t('图标资源')} · {k==='units'?unitCount:inventory.entries.filter((e:Row)=>(['image','spritetype'].includes(e.kind))===(k==='icons')).length}
     </Button>)}
     {draft.catalog&&<PhysicalLookup catalog={draft.catalog} state={state} locate={id=>{setMode('units');openEditor(id);}}/>}
   </div>}
   {inventory&&(!workspace||resourceMode)&&<div className="batch-assets" hidden={!resourceMode}>
     <AssetWorkspace onLocate={name=>{setSearch(name);setMode('units');setKind('all');}} batch={draft.catalog as any} section={mode==='icons'?'icons':'models'}/>
   </div>}
   {!resourceMode&&<>
   {!workspace&&<div className="batch-summary">
     <span><strong>{draft.catalog?.project_name||state.sources[0]?.name}</strong></span>
     {draft.catalog?.entry_audit&&<details><summary>{t('导入链路')} · {draft.catalog.entry_audit.chains.length}</summary>
       {draft.catalog.entry_audit.chains.map((c:Row)=><div key={c.id}>{c.id} · {t(c.name)} · {c.models}</div>)}
       <small>{t('去重前命中型号数，同一型号可有多条链路')}</small>
     </details>}
     <ComponentLibrary state={state}/>
     <span>{t('自动去重')} · {draft.catalog?.duplicates||0}</span>
     {draft.catalog?.registration_summary&&<span>{t('其中分类合并')} · {draft.catalog.registration_summary.folded}　{t('外国共享关系')} · {draft.catalog.registration_summary.foreign}</span>}
     {!!draft.catalog?.knowledge_review?.applied&&<span>{t('知识库命中')} · {draft.catalog.knowledge_review.applied}</span>}
     <span>{t('暂定分类')} · {view.models.filter(m=>!m.deleted&&tentative(m)).length}</span>
     <span>{t('分类冲突')} · {view.models.filter(m=>!m.deleted&&conflict(m)).length}</span>
     <span>{t('未分类')} · {view.models.filter(m=>!m.deleted&&pending(m)).length}</span>
     <span>{t('当前宿主未映射')} · {view.models.filter(m=>!m.deleted&&position(m).unmapped).length}</span>
     <span>{t('识别到登记路径')} · {state.models.filter(m=>!m.deleted&&m.source_inventory.paths?.length).length}</span>
     <span>{t('待核对定位或年份')} · {state.models.filter(m=>!m.deleted&&m.import_selected&&!assigned(m)).length}</span>
     <span>{t('匹配图标')} · {state.models.filter(m=>!m.deleted&&batchIcons(m).length).length}</span>
     <span>{t('剩余图标')} · {remaining.length}</span>
     <span>{t('资源不完整')} · {state.models.filter(m=>!m.deleted&&m.source_inventory.status!=='resolved').length}</span>
     <Input size="small" aria-label={t('批量作者')} value={batchAuthor} placeholder={t('为未署名型号填写作者')} onChange={(_,d)=>setBatchAuthor(d.value)}/>
   </div>}
   <AssetPreview state={view} model={view.models.find(m=>m.model_uid===selected)} label={model?{display:`[${model.author||t("待填写作者")}] [${state.countries.find(c=>c.country_uid===family?.country_uid)?.source_tag||''}] ${uiName(view.models.find(m=>m.model_uid===selected))}`,standard:t("合并时自动生成"),pool_name:false}:undefined}/>
   <ListPanel header={<div className="toolbar-row"><Input className="search" contentBefore={<Search24Regular/>} placeholder={t("搜索名称或源 Entity")} value={search} onChange={(_,d)=>setSearch(d.value)}/><div className="catalog-view" role="group" aria-label={t("分类视图")}>
      {(['reality','game'] as const).map(v=><Button size="small" key={v} aria-pressed={catalogView===v} appearance={catalogView===v?'primary':'subtle'} onClick={()=>setCatalogView(v)}>{v==='reality'?t('现实定位'):t('游戏定位')}</Button>)}
    </div><Select aria-label={t("导入内容筛选")} value={kind} onChange={e=>setKind(e.target.value)}><option value="all">{t("全部内容")}</option><option value="picked">{t("仅看已选")}</option><option value="blocked">{t("资源阻断")}</option><option value="pending">{t("未分类")}</option><option value="unmapped">{t("当前宿主未映射")}</option><option value="knowledge">{t("知识库命中")}</option><option value="tentative">{t("暂定分类")}</option><option value="conflict">{t("分类冲突")}</option><option value="exceptions">{t("全部分类待复核")}</option><option value="no-icon">{t('无图标型号')}</option><option value="mapped">{t("定位与年份已匹配")}</option><option value="review">{t("待核对定位或年份")}</option><option value="registered">{t("已登记模型")}</option><option value="unregistered">{t("未匹配登记路径")}</option>{Object.entries(labels).map(([k,label])=><option key={k} value={k}>{t(label)}</option>)}</Select><Text size={200}>{rows.length}{" "}{uiLanguage()==='en'&&rows.length===1?'unit':t("个单位")}</Text>{workspace&&<ModelLayoutSwitch grid={workspace.grid} change={workspace.setGrid}/>}</div>}>
    <div className="hierarchy preparation-list-scroll">{(workspace||showHierarchy)&&<ModelHierarchy grid={workspace?.grid} pickGroup={workspace?pickGroup:undefined} onPick={pickRow} onImport={target?addToProject:undefined} view={catalogView} snap={{...main,state:view,numbers:{}}} key={catalogView} models={workspace?rows:rows.filter(m=>!pending(m))} selected={selected} onSelect={openEditor} onEdit={m=>openEditor(m.model_uid)} onAdd={f=>{setJoinFamily(f.family_uid);setJoinModel('');}} onFamilyEdit={f=>{const m=rows.find(m=>(m.target_family_uid||m.pending_family?.family_uid)===f.family_uid);if(m)openEditor(m.model_uid);}} onFamilyDelete={f=>setDeleteTarget({family:f.family_uid,name:uiName(f)})} country={countryFilter} major={majorFilter} search={search}/>}
    {!workspace&&pendingByCountry(rows.filter(pending),familyIndex,countryIndex).map(([tag,items],index)=><div className="hierarchy" key={tag} data-pending-country={tag}><div className="category-heading">{tag} · {t("未分类")} · {items.length}{modelMarks(items)}</div><div className="unit-grid unit-header"><span>{t("编号")}</span>{!showHierarchy&&index===0?<ModelLegend batch/>:<span>{t("单位名称")}</span>}<span>{t("作者")}</span><span>{t("状态")}</span></div>{items.map(m=><div key={m.model_uid} className={`unit-grid unit-row ${selected===m.model_uid?'unit-selected':''}`} tabIndex={0} onClick={()=>openEditor(m.model_uid)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();openEditor(m.model_uid);}}}><input type="checkbox" className="import-check" aria-label={t("选择")+" "+uiName(m)} onKeyDown={e=>e.stopPropagation()} checked={!!m.import_selected} onClick={e=>e.stopPropagation()} onChange={e=>pickRow(m.model_uid,e.target.checked)}/><span><strong>{uiName(m)}{modelMarks([m])}</strong>{uiLanguage()==='zh'&&m.name_zh&&<small>{m.name_en}</small>}</span><span>{m.author||'—'}</span><Badge appearance="tint">{t("待定位")}</Badge></div>)}</div>)}
    {!workspace&&!rows.length&&<div className="empty">{t("没有符合条件的单位。")}</div>}
    </div>
   </ListPanel>
   {workspace?<DraftTools hiddenCount={chosen-rows.filter(m=>m.import_selected).length} {...{keep,setKeep,copyAssets,setCopyAssets,chosen,unitCount}} busy={!!busy}
      cancel={cancelAll} dirty={modelsChanged} save={()=>void run(t("保存导入草稿"),async()=>{await persist();setNotice(t("导入草稿已保存"));})}
      commit={()=>addToProject()} bulk={()=>setBulk(true)} select={()=>selectReady(true)} invert={()=>pickGroup(rows)} clear={()=>pickGroup(state.models,false)}/>:<>
   <div className="import-options">
     <span>{t('所属项目')}</span>
     <strong className="batch-owner" title={owner?.name}>{owner?.name||t('所属管理项目不可用')}</strong>
     <Button disabled={!!busy||!unitCount} title={t('选择全批资源完整且挂载明确的型号，包含筛选外型号')} onClick={()=>selectReady(false)}>{t("全选")}</Button>
     <Button appearance="primary" disabled={!!busy||!chosen||!target} onClick={()=>addToProject()}>{t("导入所选")} ({chosen})</Button>
   </div>
   <div className="import-options options-secondary">
     <Checkbox checked={keep} label={t('维持定位')} onChange={(_,d)=>setKeep(d.checked===true)}/>
     <Select aria-label={t('资源处理')} value={copyAssets?'copy':'ref'} onChange={e=>setCopyAssets(e.target.value==='copy')}>
      <option value="ref">{t('引用原 Mod')}</option><option value="copy">{t('复制到项目资源库')}</option>
     </Select>
     {keep&&<Text size={200}>{t('缺图标只显示灰圈。现实定位已确定的型号可在没有宿主映射时入库。')}</Text>}
     {!keep&&<Text size={200}>{t('保留现实分类、模型与图标，暂不绑定游戏定位。')}</Text>}
   </div>
   <div className="selection preparation-actions"><span>{t("待导入")}{" "}{state.models.filter(m=>!m.deleted&&m.import_selected).length}{" "}{t("个型号")}{!state.models.some(m=>!m.deleted&&m.import_selected)&&<small style={{display:'block'}}>{t("请打开型号，勾选“选入待导入列表”；资源阻断时请先重新检查依赖。")}</small>}</span><div className="actions"><Button disabled={!!busy} onClick={()=>selectReady(true)}>{t("选择筛选内完整型号")}</Button><Button disabled={!!busy} onClick={()=>{const next=clone(draft);next.state.models.forEach(m=>m.import_selected=false);setDraft(next);}}>{t("取消全选")}</Button><Button disabled={!!busy} onClick={cancelAll}>{t("取消修改")}</Button><Button disabled={!!busy} onClick={()=>void run('保存导入草稿',async()=>{await persist();if(!workspace)await markSaved(projectId);setNotice(uiText("导入草稿已保存，主项目未修改"));})}>{t("保存导入草稿")}</Button></div></div></>}</>}</>}
  {bulk&&<BulkEditor state={state} close={()=>setBulk(false)} apply={next=>{setDraft({...draft,state:next});setBulk(false);setSelected(null);}}/>}
  {selectedPending&&model&&family&&editorHost&&createPortal(<div className="editor-shell is-open"><SidebarResize editor/><aside className="editor preparation-editor"><div className="editor-head"><div><strong>{t("编辑单位")}</strong><small>{t(labels[model.source_inventory.category])} · {model.source_inventory.status==='resolved'?t("资源完整"):t("资源阻断")}</small></div><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={t("关闭导入编辑")} disabled={!!busy} onClick={cancelEdit}/></div><div className="editor-scroll">
   <Checkbox label={model.source_inventory.requires_attach_choice?t("将当前节点作为独立型号合并（保留自身依赖）"):t("选入待导入列表")} checked={!!model.import_selected} disabled={model.source_inventory.status!=='resolved'} onChange={(_,d)=>patchModel({import_selected:!!d.checked,attach_import_mode:model.source_inventory.requires_attach_choice?(d.checked?'whole':'dependency'):model.attach_import_mode})}/>
   {!!model.source_inventory.attachments?.length&&<Text size={200}>{t("未勾选的挂件仍会作为所选宿主的依赖提取，不会丢失。")}</Text>}
   {model.source_inventory.issues.map((s:string,i:number)=><Text key={i} className="validation">{localizeMessage(s)}</Text>)}
   <details key={model.model_uid} open={model.source_inventory.status!=='resolved'}><summary>{t("资源依赖检查")}</summary><div className="asset-fields"><PathField label={t("游戏本体依赖目录")} directory value={game} onChange={setGame}/><Button disabled={!!busy} onClick={()=>void run('重新检查资源依赖',async()=>{const saved=await persist();const result=await bridge<Draft>('preparation_recheck',{preparation_revision:saved.revision,dependency_roots:game?[game]:[]});acceptDraft(result);setNotice(`资源检查完成：${result.recheck_summary?.resolved} / ${result.recheck_summary?.total} 个型号完整`);})}>{t("重新检查依赖")}</Button></div></details>
   {!model.target_family_uid&&<FamilyRoutes key={catalogView+model.model_uid} defaultGame={catalogView==='game'} state={state} row={{...family,...model,route_uid:position(model).route?.route_uid||''}} onChange={patch=>{if(model.target_family_uid)return;const next=clone(draft);const m=next.state.models.find(m=>m.model_uid===selected)!;const f=m.pending_family;Object.assign(m,patch);Object.assign(f,{major_class:patch.major_class||f.major_class,subrange:patch.subrange||f.subrange});setDraft(next);}}/>}
   {(model.family_mode==='existing'||model.target_family_uid)?<>
   <Field label={<span>{t("英文改型后缀")}{" "}<span className="field-required">{t("必填")}</span></span>}><Input contentBefore={<span className="variant-base-prefix">{model.target_family_uid?family.name_en:t("先选择家族")}</span>} value={model.variant_suffix??variantNames(model,family).variant_suffix} onChange={(_,d)=>patchModel({variant_suffix:d.value})}/></Field>
   <Field label={t("中文改型后缀")}><Input contentBefore={<span className="variant-base-prefix">{model.target_family_uid?family.name_zh||family.name_en:t("先选择家族")}</span>} value={model.variant_suffix_zh??''} onChange={(_,d)=>patchModel({variant_suffix_zh:d.value})}/></Field>
   <Text size={200}>{t("完整名称：")}{uiName(view.models.find(m=>m.model_uid===model.model_uid))}{t("。中文后缀留空时使用英文后缀。")}</Text>
   </>:<>{workspace&&<section className="asset-fields" data-family-editor>
     <FamilyNames key={model.model_uid} state={{...state,families:families.filter(f=>f._base_uid!==model.model_uid),models:[...main.state.models,...view.models]}}
       row={{...model,...model.pending_family,family_uid:'',name_en:model.name_en,name_zh:model.name_zh,reality_role:model.reality_role}} change={patchFamily}/>
   </section>}<Field label={<span>{t("英文名称")}{" "}<span className="field-required">{t("必填")}</span></span>}><Input value={model.name_en} onChange={(_,d)=>patchModel({name_en:d.value})}/></Field>
   <Field label={t("中文名称")}><Input value={model.name_zh} onChange={(_,d)=>patchModel({name_zh:d.value})}/></Field></>}
   {!model.target_family_uid&&<Field label={t("来源国家")}><Select value={model.pending_family.country_uid||''} onChange={e=>patchModel({pending_family:{...model.pending_family,country_uid:e.target.value}})}>
    <option value="">{t("请选择来源国家")}</option>
    {state.countries.map(c=><option key={c.country_uid} value={c.country_uid}>{c.source_tag==='GEN'?t("GEN 通用库"):c.source_tag}</option>)}
   </Select></Field>}
   <Field label={t("接收国家")}><Select value={model.recipient_tag||''} onChange={e=>patchModel({recipient_tag:e.target.value})}>
    <option value="">{t("请选择接收国家")}</option>
    {state.countries.map(c=><option key={c.country_uid} value={c.game_tag||c.source_tag}>{c.source_tag==='GEN'?t("GEN 通用库"):c.game_tag||c.source_tag}</option>)}
   </Select></Field>
   {!!Object.keys(model.original_choices||{}).length&&<small>{t('跨国导出采用上方已选范围，接收国家仅用于普通部署。')}</small>}
   <div className="position-display-toggles"><Text>{t("基础型号")}</Text><Switch aria-label={t("基础型号或选择已有家族")} disabled={state.models.some(m=>!m.deleted&&m.target_family_uid===model.pending_family?.family_uid)} checked={model.family_mode==='existing'||!!model.target_family_uid} onChange={(_,d)=>patchModel({family_mode:d.checked?'existing':'base',target_family_uid:'',is_base:!d.checked})}/><Text>{t("选择已有家族")}</Text></div>
   {(model.family_mode==='existing'||model.target_family_uid)?<><Field label={t("已有家族")}><Select value={model.target_family_uid||''} onChange={e=>joinTarget(e.target.value)}><option value="">{t("选择模型管理或本批家族")}</option>{joinChoices.map(f=><option key={f.family_uid} value={f.family_uid}>{f._origin==='main'?t("模型管理"):t("本批导入")} · {uiName(f)}</option>)}</Select></Field><Text size={200}>{t("继承基础型号的定位和年份。主项目型号不会显示在导入列表中。")}{model.target_family_uid&&<>{" "}{t("当前家族：")}{family.name_zh||family.name_en}{t("；服役年份：")}{family.first_service_year||t("未填写")}{t("；游戏定位：")}{state.routes.find(r=>r.route_uid===view.models.find(m=>m.model_uid===model.model_uid)?.route_uid)?.name||t("未匹配")}。</>}</Text></>:<>
   <Text size={200}>{t("以当前型号名称创建家族，家族名称与定位随基础型号更新。")}</Text>
   <Field label={<span>{t("基础型号服役起始年份")}{" "}<code>first_service_year</code> <span className="field-required">{t("生成必填")}</span></span>}><Input type="number" value={family.first_service_year??''} onChange={(_,d)=>patchFamily({first_service_year:d.value?Number(d.value):null})}/><Text size={200}>{t("服役年份决定装备年份和权重年代，草稿可暂留空。")}</Text></Field>
   </>}

   <Field label={workspace?t("作者"):<span>{t("作者")}{" "}<span className="field-required">{t("必填")}</span></span>}><Input value={model.author} onChange={(_,d)=>patchModel({author:d.value})}/></Field>
   {advanced&&catalogView==='reality'&&model.source_role_review&&<details open><summary>{t('AI 分类复核')}</summary>
     <div>{t('扫描原判')} · {model.source_role_review.original_role||t('未分类')}</div>
     <div>{model.source_role_review.note}</div>
   </details>}
   {advanced&&<Evidence key={model.model_uid} inventory={model.source_inventory} audit={draft.catalog?.entry_audit}/>}
   {!!model.source_inventory.aliases?.length&&<details><summary>{t('已合并的模型别名')} · {model.source_inventory.aliases.length}</summary>{model.source_inventory.aliases.map((a:Row)=><div key={a.entity}><code>{a.entity}</code> {a.memberships?.map((e:Row)=>[e.country,e.sprite].join(' ')).join(' / ')}</div>)}</details>}
   <div className="import-one">
     <Text>{t('所属项目')} · {owner?.name||t('所属管理项目不可用')}</Text>
     <Checkbox checked={keep} label={t('维持定位')} onChange={(_,d)=>setKeep(d.checked===true)}/>
     <Button disabled={!!busy||!target} onClick={()=>addToProject(model.model_uid)}>{t('仅加入此型号')}</Button>
     {model.source_inventory.plugin_card&&<small>{model.source_inventory.plugin_card.equipment} · {model.source_inventory.plugin_card.technology}<br/>{model.source_inventory.plugin_card.icon}</small>}
   </div>
   <section className="icon-choice">
    {(!!sourceRoutes.length||!!model.source_inventory.special_projects?.length)&&<details>
     <summary>{t('原始链路与使用范围')} · {sourceRoutes.length+(model.source_inventory.special_projects?.length||0)} · {t('已选')} {Object.keys(model.original_choices||{}).length}</summary>
     <small>{t('使用范围来自原始登记。来源国家单独指定，大洲和全球条件由游戏判断。')}</small>
     {(model.source_inventory.entity_chain||[]).map((d:Row)=><small key={d.entity}>{d.entity} {d.clone&&'← '+d.clone} {d.mesh} · {d.file} ({d.line})</small>)}
     {model.source_inventory.special_projects?.map((p:Row,i:number)=><small key={'sp'+i} title={[p.file+' ('+p.line+')',...(p.conditions||[]),...(p.output?.limits||[]),...[...(p.output?.path||[]),...(p.context?.path||[]),...(p.call?.path||[])].flatMap((a:Row)=>a.guards?.map((g:Row)=>g.code)||[])].join('\n')}>
      {[p.project,p.viaTech,p.call?.effect,p.gate?.condition,p.equipment,p.unit||p.raid,p.link].filter(Boolean).join(' → ')}
      {p.zh?.[0]?.value&&' · '+p.zh[0].value}{p.en?.[0]?.value&&' · '+p.en[0].value}
     </small>)}
     {!model.source_inventory.plugin_card&&<small>{t('默认只保留证据。选择原生池或插件联动后，导入项目时添加对应的共享规则。联动采用管理器权重，预设转为候选卡。')}</small>}
     {!model.source_inventory.plugin_card&&sourceRoutes.some((r:Row)=>r.native)&&
      <div style={{display:'flex',gap:4,flexWrap:'wrap'}}>
       <Button size="small" onClick={()=>patchModel({original_choices:Object.fromEntries(sourceRoutes.filter((r:Row)=>r.native).map((r:Row)=>[r.index,'native']))})}>{t('改用全部可转换原生池')}</Button>
       <Button size="small" onClick={()=>patchModel({original_choices:{}})}>{t('清空分配选择')}</Button>
      </div>}
     {sourceRoutes.map((r:Row)=>{
       const links=r.source.memberships,link=links[r.local],pool=link.pool||{};
       const mode=model.original_choices?.[r.index]||'off';
       return <div key={r.index} style={{borderTop:'1px solid var(--colorNeutralStroke2)',padding:'8px 0',display:'grid',gap:4}}>
        <strong>{r.scope||t('使用国家待核对')} · {r.equipment}</strong>
        <small>{r.source.entity} · {r.evidence} · {link.file} ({link.line})</small>
        {r.context.map((n:number)=><small key={n}>{links[n].unscoped_count?t('待判定授予')+' × '+links[n].unscoped_count+' · ':''}{links[n].duplicate_of&&links[n].duplicate_of+' → '}{links[n].technology||links[n].archetype||links[n].kind} · {links[n].file} ({links[n].line})</small>)}
        {['ideologies','cultures','sub_units','limit','weight','models_weight','icons_weight','unsupported'].map(k=>pool[k]!=null&&<small key={k}>{k} = {Array.isArray(pool[k])?pool[k].join(' ')||'{}':pool[k]}</small>)}
        {pool.models?.length>1&&<small>{t('共用模型池')} · {pool.models.join(' / ')}</small>}
        {pool.icons?.length>0&&!r.icon&&<small>{t('池内图标')} · {pool.icons.join(' / ')}</small>}
        {r.icon&&<small>{r.icon} → {r.dds||t('图标待核对')}{r.sprite&&' · '+r.sprite.file+' ('+r.sprite.line+')'}</small>}
        {r.production&&<small>{t('生产')} · {r.production.key} → {r.production.path}</small>}
        {[r.zh,r.en].filter(Boolean).map((v:Row,j:number)=><small key={j}>{v.level} · {v.key} → {v.value}{v.chain.map((s:Row)=>' · '+s.key+' '+s.file+' ('+s.line+')').join('')}</small>)}
        {r.conflicts&&<small>{t('名称待核对')} · {r.conflicts.join(' / ')}</small>}
        {!model.source_inventory.plugin_card&&(r.native||r.managed?<Select aria-label={t('原始分配')+' '+r.index} value={mode} onChange={ev=>{
          const choices={...model.original_choices};
          if(ev.target.value==='off')delete choices[r.index];else choices[r.index]=ev.target.value;
          patchModel({original_choices:choices});
        }}>
         <option value="off">{t('仅记录来源')}</option>
         {r.native&&<option value="native">{t('保留原生池')}</option>}
         {r.managed&&<option value="managed">{t('转换为插件联动')}</option>}
        </Select>:<small>{t('仅记录来源，需人工确认对应关系')}</small>)}
       </div>;
     })}
    </details>}
    <strong>{t('当前型号的候选图标')} · {candidates.length}</strong>
    <small>{iconPath(model)||(batchIcons(model).length?t('使用原始分配中的图标'):t('暂无图标，可直接导入'))}</small>
    {model.source_inventory.plugin_card?.icon_warning&&<small>{model.source_inventory.plugin_card.icon_warning}</small>}
    {current&&<small style={{overflowWrap:'anywhere'}}>{t(current.reason||current.stage||'登记')} · {current.key||current.icon} {current.file&&<>{current.file} #{current.line}</>}</small>}
    {current?.fallback&&<small>{t('这张图来自装备或科技，可能是通用图标。')}</small>}
    {relation?.ambiguous&&candidates.length>0&&model.manual_icon==null&&<small>{t('同级候选不唯一，请手动选择')}</small>}
    <Select key={model.model_uid} aria-label={t('指定图标')} value={model.manual_icon??'auto'} onChange={e=>patchModel({manual_icon:e.target.value==='auto'?undefined:e.target.value})}>
      <option value="auto">{t('自动匹配')}</option>
      <option value="">{t('不使用图标')}</option>
      {model.manual_icon&&!current&&<option value={model.manual_icon}>{t('保留手选')} · {model.manual_icon}</option>}
      {candidates.map(o=><option value={o.icon_path} key={o.icon_path}>{t(o.reason||o.stage||'登记')} · {o.icon_path.split('/').pop()} {o.fallback?t('通用候选'):''} {o.dependency?t('来自依赖'):''}</option>)}
    </Select>
    {!!candidates.length&&<IconReview key={model.model_uid} items={candidates} uid={model.model_uid} choose={p=>patchModel({manual_icon:p})}/>}
   </section>
   {advanced&&<NameCandidates model={model} names={names} hints={hints} variant={variant} useName={useName}/>}
   {model.source_inventory.host_tier&&<small>{model.source_inventory.host_tier.technology} · {model.source_inventory.host_tier.equipment}</small>}
   <details><summary>{t('模型登记路径')} · {model.source_inventory.paths?.join(' / ')||t('未匹配登记路径')}</summary>
   {(model.source_inventory.memberships||[]).map((item:Row,i:number)=><div key={i} style={{overflowWrap:'anywhere'}}>{item.kind||'graphic_db.models'} · {item.country} {item.equipment||item.equipment_candidates?.join(', ')} · {item.technology} · {item.file} ({item.line})</div>)}
   {model.source_inventory.suggested_year&&<small>{t('年份取自最早匹配的装备科技，可手动修改。')}</small>}</details>
   <details><summary>{t("导入选项与资源依赖")}</summary><div className="asset-fields">   {model.source_inventory.requires_attach_choice&&!!model.source_inventory.attachments?.length&&<Field label={t("attach 导入方式")}><Select value={model.attach_import_mode||'pending'} onChange={e=>{const mode=e.target.value;patchModel({attach_import_mode:mode,import_selected:mode==='whole'&&model.source_inventory.status==='resolved'});}}><option value="pending">{t("请选择处理方式")}</option><option value="whole">{t("导入整个组合（保留全部依赖）")}</option><option value="children">{t("单独导入子模型（在下方选择）")}</option><option value="dependency">{t("仅作依赖（不建立型号）")}</option></Select></Field>}
   {model.attach_import_mode==='children'&&<div className="asset-fields">{[...new Set<string>((model.source_inventory.attachments||[]).map((a:Row)=>a.target))].map(entity=>{const child=state.models.find(m=>!m.deleted&&m.source_entity===entity);return <div key={entity}><Checkbox label={entity} checked={!!child?.import_selected} disabled={!child||child.source_inventory.status!=='resolved'} onChange={(_,d)=>{const next=clone(draft);const target=next.state.models.find(m=>m.source_entity===entity)!;target.import_selected=!!d.checked;target.attach_import_mode=d.checked?'whole':'dependency';setDraft(next);}}/>{child&&<Button appearance="subtle" onClick={()=>openEditor(child.model_uid)}>{t("编辑此子模型")}</Button>}</div>;})}</div>}
   <Field label={t("替换网格声明 pdxmesh")}><Input value={model.source_mesh_override||''} onChange={(_,d)=>patchModel({source_mesh_override:d.value.trim()})} placeholder={t("留空沿用来源；换贴图可选用已有材质声明名")}/></Field>
   <Field label={t("完整复用已有型号外观")}><Select value={model.reuse_model_uid||''} onChange={e=>patchModel({reuse_model_uid:e.target.value})}><option value="">{t("沿用来源资源")}</option>{[...main.state.models,...state.models].filter(m=>m.model_uid!==model.model_uid&&!m.deleted&&m.source_recipe).map(m=><option key={m.model_uid} value={m.model_uid}>{m.name_en}</option>)}</Select></Field>
</div></details>
   {model.source_inventory.entry_confirmation&&<Text size={200}>{model.source_inventory.entry_confirmation.evidence}</Text>}
   <details><summary>{t("原始入口与依赖用途")}</summary><code>{model.source_entity}</code>{model.source_inventory.memberships.map((m:Row,i:number)=><p key={i}>{m.country} / <code>{m.equipment}</code> · {m.file}:{m.line}</p>)}{model.source_inventory.used_by.map((u:Row,i:number)=><p key={i}><code>{u.source}</code><br/>{u.kind==='clone'?t("继承父级"):t("挂件")}：{u.slot||'—'}{" "}{t("· 挂点")}{" "}<code>{u.node||'—'}</code></p>)}</details>
   <details><summary>{t("提取文件（")}{model.source_inventory.physical_files.length}{uiLanguage()==='en'?')':'）'}</summary>{model.source_inventory.physical_files.map((f:Row)=><p key={f.relative}><code>{f.relative}</code></p>)}</details>
   {advanced&&<Text size={200}>UUID · {model.model_uid}</Text>}
  </div><div className="editor-foot"><Button icon={<Delete24Regular/>} disabled={!!busy} onClick={()=>setDeleteTarget({model:model.model_uid,name:model.name_zh||model.name_en})}>{t("删除型号")}</Button><Button disabled={!!busy} onClick={cancelEdit}>{t("取消")}</Button><Button icon={<Save24Regular/>} disabled={!!busy} appearance="primary" onClick={()=>void run('保存导入草稿',async()=>{await persist();if(!workspace)await markSaved(projectId);setNotice(uiText("导入草稿已保存"));})}>{t("保存")}</Button></div></aside></div>,editorHost)}
 </>;
}

export function NameCandidates({model,names,hints,variant,useName}:{model:Row;names:Row[];hints:Row[];variant:boolean;useName:(key:string,value:string)=>void}){
 return <>   {!!(names.length||hints.length)&&<details key={'labels-'+model.model_uid} style={{overflowWrap:'anywhere'}}>
     <summary>{t('名称候选与来源')} · {names.length+hints.length}</summary>
     {names.map((l,i)=><div key={i} style={{marginTop:8}}>
       <small>{t(l.reason||'本地化键')} · {l.key} {l.file&&<>{l.file} #{l.line}</>}</small>
       <div>{l.lang==='english'?t('英文'):t('中文')} · {l.value}</div>
       {!variant&&<Button size="small" onClick={()=>useName(l.lang==='english'?'name_en':'name_zh',l.value)}>{l.lang==='english'?t('采用英文名'):t('采用中文名')}</Button>}
     </div>)}
     {hints.map((h,i)=><div key={i} style={{marginTop:8}}>
       <small>{t('变量名线索')} · {h.key}</small><div>{h.value}</div>
       {!variant&&<><Button size="small" onClick={()=>useName('name_en',h.value)}>{t('采用英文名')}</Button>
       <Button size="small" onClick={()=>useName('name_zh',h.value)}>{t('采用中文名')}</Button></>}
     </div>)}
   </details>}</>;
}
