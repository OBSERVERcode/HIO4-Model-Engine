import {useAdvanced} from './DisplayMode';
import LoadingRing from './LoadingRing';
import PathField from './PathField';
import {TextureImage} from './ImportTextures';
import {JointReview} from './JointReview';
import {useSaveHandler,useSpace} from './ProjectTabs';
import {PanelHistory} from './ProjectHistory';
import {useContext,useLayoutEffect} from 'react';
import {useProjectId} from './api';
import {prepareIcons,prepareBlueprints,type BlueprintJob} from './RenderedIcons';
import {ExportPresets} from './ExportPresets';
import {ExportEffects} from './ExportEffects';
import {NamePattern} from './NamePattern';
import {ExportSwitch} from './ExportSwitch';
import './exportWorkspace.css';
import {t as uiText} from './i18n';
import {prefixPreview,projectPrefixes} from './PrefixFields';
import {ModOptions,defaults,hasStages,type Options} from './ModOptions';
import {LocalMod} from './LocalMod';
import {TierSettings} from './TierSettings';
import {ProjectTitlePatterns,titleSettings} from './NamePattern';
import {ResourceReview} from './ResourceReview';
import {useEffect,useRef,useState} from 'react';
import {PluginControls,DesignerControls,LegacyPatchFilters} from './PluginControls';
import {ExportReview,setTier} from './ExportReview';
import {useUiLanguage} from './i18n';
import {Button,Field,Select,Text} from '@fluentui/react-components';
import {useProjectBridge,type Snapshot,type State,type Row} from './api';

// SQLite returns sorted object keys. Loading an identical preset must stay clean.
function signature(value:Row){
 return JSON.stringify(value,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
  Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
}
type Props={onApplied:(s:Snapshot)=>void;confirmSaved:(s?:Snapshot)=>Promise<void>;onHostSettings:()=>void;onOpen:(uid:string)=>void;state:State;disabled:boolean;save:(next:State,label:string,checkpoint?:boolean)=>Promise<unknown>};
export function PluginExport(props:Props){
 const recheck=useRef(false);
 const [section,select]=useState('basic');
 return <ExportPanel {...props} section={section} select={select} recheck={recheck}/>;
}

function ExportPanel({onHostSettings,state,disabled,save,onOpen,recheck,section,select,confirmSaved,onApplied}:Props&{section:string;select:(key:string)=>void;recheck:{current:boolean}}){
 const [form,setForm]=useState(()=>defaults(state));
 const savedPrefixes=projectPrefixes(state.project);
 const [prefixes,setPrefixes]=useState(savedPrefixes);
 const prefixChanged=prefixes.file_prefix!==savedPrefixes.file_prefix||prefixes.symbol_prefix!==savedPrefixes.symbol_prefix;
 const {busy:workspaceBusy}=useSpace();
 const id=useProjectId();
 const report=useContext(PanelHistory);
 const en=useUiLanguage()==='en';
 const bridge=useProjectBridge();
 const active=new Set(state.models.filter(m=>m.enabled&&!m.deleted).map(m=>m.model_uid));
 const tags=[...new Set<string>(state.deployments.filter(d=>active.has(d.model_uid)&&d.enabled!==false&&!d.deleted&&/^[A-Z0-9]{3}$/.test(d.game_tag)&&d.game_tag!=='GEN').map(d=>d.game_tag))].sort();
 const settings=state.project.export_settings||{};
 const savedPrefs={flags:settings.icon_flags===true,renderAll:settings.icon_policy==='all',
   country:tags.includes(settings.country)?settings.country:tags.includes('USA')?'USA':tags[0]||''};
 const [prefs,setPrefs]=useState(savedPrefs);
 const {flags,renderAll,country}=prefs;
 const [busy,setBusy]=useState(false);
 const [diagnosing,setDiagnosing]=useState(false);
 const [resources,setResources]=useState<Row>();
 async function diagnose(){
  setIconStatus('');select('check');setBusy(true);setCross(true);setDiagnosing(true);setError('');setResources(undefined);setResult(null);
  try{setResources(await bridge<Row>('project_resources',{revision:state.project.revision}))}
  catch(e){setError(e instanceof Error?e.message:String(e))}
  finally{setBusy(false);setDiagnosing(false)}
 }
 const [result,setResult]=useState<Row|null>(null);
 const [iconStatus,setIconStatus]=useState('');
 const [iconTask,setIconTask]=useState<AbortController>();
 const [error,setError]=useState('');
 const [native,editNative]=useState<string>(state.project.cross_native||'');
 const [controls,setControls]=useState<Row>(state.project.plugin_controls||{});
 const profile=state.project.model_import?.host_kind||'vanilla';
 const original={titles:titleSettings(state.project),format:state.project.model_import?.name_format??'[{year}] {name}',formatCards:!!state.project.model_import?.format_cards,rules:state.project.tier_inheritance?.[profile]||[],preferences:state.project.tier_preferences?.[profile]||{}};
 const [options,setOptions]=useState<Row>(original);
 const changed=signature(options)!==signature(original)||native!==(state.project.cross_native||'')||signature(controls)!==signature(state.project.plugin_controls||{});
 const [crossMode,setCross]=useState(false);
 const canPatch=country==='USA'&&state.project.model_import?.host_kind==='utt';
 useEffect(()=>{
  if(recheck.current){
   recheck.current=false;
   void publish(true);
  }
 },[state.project.revision]);
 async function pin(uid:string,c:Parameters<typeof setTier>[2],value:string){
  if(locked)return;
  setBusy(true);setError('');
  try{
   const next=setTier(state,uid,c,value);
   recheck.current=true;
   await save(next,value?'按接收国指定科技档位':'清空接收国科技档位');
  }catch(e){recheck.current=false;setError(e instanceof Error?e.message:String(e))}
  finally{setBusy(false)}
 }
 const multi=!!controls.multi027 && form.mode==='enhanced';
 const experiment=!multi && !!controls.b2f && form.mode==='enhanced';
 const normalize=(input:Options)=>{
  if(input.scope==='stage'&&!hasStages(state))input={...input,scope:'project'};
  if(input.scope!=='project'&&input.standalone&&!multi)input={...input,standalone:false};
  return multi?{...input,scope:'project',installer:false}:experiment?{...input,scope:'project',standalone:false,installer:false}:input;
 };
 const delivery=normalize(form);
 const changeControls=(next:Row)=>{setControls(next);clear()};
 const unsaved=prefixChanged||changed||signature(prefs)!==signature(savedPrefs)||signature(delivery)!==signature(normalize(defaults(state)));
 const [writing,setWriting]=useState(false);
 const locked=disabled||busy||workspaceBusy||unsaved||writing;
 const usesPrefix=delivery.scope!=='stage'&&!experiment;
 const prefixError=(usesPrefix||prefixChanged)?prefixPreview(profile,prefixes,delivery.author,en).error:undefined;
 const incomplete=!form.name.trim()||!form.version.trim()||!!prefixError;
 const data={form,controls,options,native,prefixes,prefs};
 function clear(){setIconStatus('');setResult(null);setResources(undefined);setError('')}
 function restore(d:typeof data){
  setPrefs(d.prefs);setPrefixes(d.prefixes);setForm(d.form);setControls(d.controls);setOptions(d.options);editNative(d.native);clear();
 }
 const draftKey=JSON.stringify(data);
 function payload(base:State){
    if(prefixError)throw Error(prefixError);
    if(incomplete)throw Error(en?'Enter the Mod name and version.':'请填写作品名称和版本。');
    if(new Set(options.rules.map((r:Row)=>r.tag+'|'+r.role)).size!==options.rules.length)throw Error('同一接收国和科技路线只能有一条规则');
    return {...base,project:{...base.project,...prefixes,...options.titles,cross_native:native,plugin_controls:controls,
      export_settings:{...settings,...delivery,icon_flags:flags,icon_policy:renderAll?'all':'missing',country},
      tier_inheritance:{...base.project.tier_inheritance,[profile]:options.rules},
      tier_preferences:{...base.project.tier_preferences,[profile]:options.preferences},
      model_import:{...base.project.model_import,name_format:options.format,format_cards:options.formatCards}}}
 }
 // Serialize revisions. A later edit (including reverting a switch) wins even
 // when the previous request hasn't returned yet. Keep focus during writes.
 const base=useRef(state);
 const latest=useRef({draftKey,payload,unsaved});
 const pending=useRef<Promise<Snapshot|undefined>|undefined>(undefined);
 const textEdit=useRef(false);
 const savedForm={form:defaults(state),prefixes:savedPrefixes,options:original,controls:state.project.plugin_controls||{},native:state.project.cross_native||'',prefs:savedPrefs};
 useLayoutEffect(()=>{
  if(base.current.project.revision!==state.project.revision){
   base.current=state;
   restore(savedForm); // External undo/redo or reload.
  }
 },[state.project.revision]);
 async function flush():Promise<Snapshot|undefined>{
  if(pending.current)return pending.current;
  if(!latest.current.unsaved)return;
  setWriting(true);
  const run=async()=>{
   for(;;){
    const draft=latest.current;
    const next=draft.payload(base.current);
    const result=await bridge<Snapshot>('save',{state:next,revision:base.current.project.revision,label:'保存导出设置'});
    base.current=result.state;
    onApplied(result);
    if(latest.current.draftKey===draft.draftKey)return result;
   }
  };
  pending.current=run().catch(e=>{
   setError(e instanceof Error?e.message:String(e));throw e;
  }).finally(()=>{pending.current=undefined;setWriting(false)});
  return pending.current;
 }
 useLayoutEffect(()=>{
  latest.current={draftKey,payload,unsaved};
  report({scope:'export',value:data,dirty:unsaved||writing,busy,writing,apply:restore,flush});
  return ()=>report(undefined);
 },[report,draftKey,busy,unsaved,writing,state.project.revision]);
 useEffect(()=>{
  if(!unsaved||busy||disabled||workspaceBusy||error||writing)return;
  const timer=setTimeout(()=>void flush().catch(()=>{}),textEdit.current?450:0);
  return ()=>clearTimeout(timer);
 },[draftKey,unsaved,busy,disabled,workspaceBusy,error,writing]);
 useSaveHandler('draft',async (copy,recovery)=>{
  if(disabled||busy)throw Error(en?'Finish the current operation first.':'请先完成当前操作。');
  try{
   if(copy&&!pending.current)return {revision:state.project.revision,state:unsaved?payload(state):undefined};
   const saved=await flush();
   if(copy)return {revision:base.current.project.revision};
   await confirmSaved(saved);
   return true;
  }catch(e){if(!recovery)setError(e instanceof Error?e.message:String(e));throw e}
 });
 const advanced=useAdvanced();
 const sections=[['basic',en?'Basics':'基本设置'],['rules',en?'Model rules':'模型规则'],['titles',en?'Names & display':'名称与显示'],['check',en?'Review & export':'检查与导出']];
 const changeOptions=(v:Row)=>{setOptions(v);clear()};
 async function publish(preview_only=false,legacy?:'input'|'024'){
  select('check');setCross(!legacy);setResources(undefined);setBusy(true);setError('');setResult(null);
  const request={icon_policy:renderAll?'all':'missing',...(legacy?{country,utt:legacy==='024'}:{mod:{...delivery,installer:delivery.mode==='enhanced'&&delivery.installer},preview_only})};
  setIconStatus(preview_only?(renderAll?(en?'Check only. Export will re-render automatic icons.':'检查不出图。正式导出将重新渲染普通自动图标。'):(en?'Check only. Export will render missing icons only.':'检查不出图。正式导出只渲染缺少图标的型号。')):(en?'Collecting equipment icons…':'正在统计装备图标…'));
  try{
   const revision=state.project.revision;
   let generated_icons,generated_blueprints;
   if(!preview_only){
    const {icons:jobs,blueprints}=await bridge<{icons:string[];blueprints:BlueprintJob[]}>('icon_plan',{...request,revision,include_blueprints:true});
    if(!jobs.length&&!blueprints.length)setIconStatus('');
    else{
     const task=new AbortController();
     setIconTask(task);
     if(jobs.length)generated_icons=await prepareIcons(state,id,jobs,task.signal,(done,pinned,failed,reused)=>{
      const made=done-pinned-reused-failed.length;
      setIconStatus((en?`Equipment icons ${done}/${jobs.length} · ${pinned} high-poly · ${reused} saved · ${made} generated · ${failed.length} failed`:
      `装备图标 ${done}/${jobs.length} · 指定高模 ${pinned} · 复用 ${reused} · ${renderAll?'重渲':'补渲'} ${made} · 失败 ${failed.length}`)+
       (failed.length?(en?' · Using previous fallback rules · ':' · 失败项沿用原有回退规则 · ')+failed.slice(0,3).join(' / '):''));
     },flags,renderAll);
     if(blueprints.length){
      const progress=(done:number)=>setIconStatus((en?'Rendering blueprints ':'正在渲染蓝图 ')+done+'/'+blueprints.length);
      progress(0);
      generated_blueprints=await prepareBlueprints(state,id,blueprints,task.signal,progress);
      setIconStatus('');
     }
     setIconTask(undefined);
    }
   }
   setResult(await bridge<Row>('plugin_export',{...request,revision,generated_icons,generated_blueprints}));
  }
  catch(e){setIconStatus('');setError(e instanceof Error?e.message:String(e));}
  finally{setBusy(false);setIconTask(undefined);}
 }
 return <div data-export-page data-project-dirty={unsaved||writing} data-project-busy={busy||writing} inert={workspaceBusy}
  onClickCapture={()=>{textEdit.current=false}}
  onChangeCapture={e=>{textEdit.current=(e.target as Element).matches('textarea,input:not([type=checkbox],[type=radio],[type=button])')}}>
  <div className="pagehead"><div><Text size={700} weight="semibold">{en?'Export Mod':'Mod 导出'}</Text><p>{en?'Export the saved project. Upload only the folder containing descriptor.mod.':'根据已保存的项目生成 Mod。上传工坊时只选 mod 下含 descriptor.mod 的作品文件夹。'}</p></div></div>
  <div className="card cross-export">
   <nav className="export-sections" aria-label={en?'Export settings':'导出设置'}>
    {sections.map(([key,label])=><button type="button" key={key} data-export-section={key} aria-pressed={section===key} onClick={()=>select(key)}>{label}</button>)}
   </nav>
   <ExportPresets stageReady={hasStages(state)} icons={{flags,renderAll}} revision={state.project.revision} host={profile} form={delivery} controls={controls} options={options} disabled={disabled||busy||writing||unsaved}
     apply={d=>restore({...d,native,prefixes,prefs:{...prefs,...d.icons}})}/>
   {delivery.mode==='native'&&<small data-native-controls>{en?'Native export keeps plugin settings but does not use them. Switch to enhanced to edit them.':'纯原生导出保留插件配置，切换至插件增强后可编辑并生效。'}</small>}
   <div hidden={section!=='basic'}>
   <ModOptions stageReady={hasStages(state)} prefixes={prefixes} changePrefix={(key,value)=>{setPrefixes({...prefixes,[key]:value});clear()}}
     showPrefixes={usesPrefix||prefixChanged} onHostSettings={onHostSettings} unsaved={unsaved||writing} multi={multi} experiment={experiment} value={delivery} update={delta=>{setForm({...form,...delta});setResult(null);setError('');setResources(undefined)}} disabled={disabled||busy} utt={profile==='utt'} host={profile}/>
   </div>
   <div hidden={section!=='rules'}><div className="export-settings">
    <div className="export-stack"><TierSettings state={state} options={options} set={changeOptions} disabled={disabled||busy}/></div>
    <PluginControls state={state} value={controls} disabled={busy||disabled||delivery.mode==='native'} change={changeControls}/>
   </div></div>
   <div hidden={section!=='titles'}><div className="export-settings">
    <div className="export-stack">
     <section className="settings-block" data-flag-settings>
      <header><ExportSwitch data-export-flags label={en?'Export with flags':'合成国旗'} checked={flags} disabled={disabled||busy}
        onChange={value=>{setPrefs({...prefs,flags:value});clear()}}/></header>
      <div className="setting-body"><small>{en?'Add the country of origin flag to the top left of generated DDS icons. Preview and source images stay unchanged.':'在导出的装备图标左上角添加来源国旗。预览和底图保持不变。'}</small></div>
     </section>
     <section className="settings-block" data-icon-settings>
      <header>{en?'Icon options':'图标选项'}</header>
      <div className="setting-body">
       <Select data-export-icon-policy aria-label={en?'Icon options':'图标选项'} disabled={disabled||busy} value={renderAll?'all':'missing'}
         onChange={(_,d)=>{setPrefs({...prefs,renderAll:d.value==='all'});clear()}}>
        <option value="all">{en?'Re-render all icons':'全部重新渲染'}</option>
        <option value="missing">{en?'Render missing icons':'渲染缺失项'}</option>
       </Select>
       <small>{en?'Imported icons and saved high-poly renders are always preserved. Re-rendering applies only to automatic icons.':'始终保留手动导入的图标和已保存的高模图。重新渲染仅作用于普通自动图标。'}</small>
      </div>
     </section>
     <section className="settings-block" data-format-settings>
      <header><ExportSwitch label={en?'Format model names':'模型名称格式'} checked={options.formatCards} disabled={disabled||busy} onChange={formatCards=>changeOptions({...options,formatCards})}/></header>
      <div className="setting-body">
       <NamePattern kind="model" label={en?'Naming pattern':'命名规则'} disabled={disabled||busy} value={options.format} change={format=>changeOptions({...options,format})}/>
       <small>{en?'For linked cards without individual names.':'应用到联动卡，手填名称优先。'}</small>
      </div>
     </section>
     <DesignerControls value={controls} disabled={busy||disabled||delivery.mode==='native'} change={changeControls}/>
    </div>
    <ProjectTitlePatterns value={options.titles} disabled={busy||disabled} change={titles=>changeOptions({...options,titles})}/>
   </div></div>
   {section==='check'&&<section className="export-destination">
    <strong>{delivery.name} · {delivery.version}</strong>
    <span>{profile.toUpperCase()} · {delivery.scope==='project'?(en?'Entire project':'整个项目'):delivery.scope==='stage'?'UTT USA':(en?'Shared assignments':'共享分配')} · {delivery.standalone?(en?'Include assets':'独立资源'):(en?'Reference files':'引用资源')}</span>
    <span>{en?'Destination':'输出目录'} · {delivery.folder.trim()||(en?'Default location':'默认位置')}</span>
    <small>{en?'Export replaces the entire output. Restore earlier exports from Local Mods.':'导出会覆盖整个作品，可在「本地 Mod」中回退历史版本。'}</small>
   </section>}
   {section==='check'&&<fieldset className="mod-cover"  data-mod-cover disabled={disabled||busy}>
    <div className="mod-cover-preview">
     {form.cover?<TextureImage path={form.cover} label={en?'Mod cover':'Mod 封面'} small cover/>:
      <img src="/model-manager-pro.png" alt={en?'Manager icon':'管理器图标'}/>}
    </div>
    <div>
     <PathField label={en?'Mod cover':'Mod 封面'} kind="cover" value={form.cover}
       clearLabel={en?'Restore default':'恢复默认'} onChange={cover=>{setForm(prev=>({...prev,cover}));clear()}}/>
     <small>{!form.cover&&(en?'Default · Manager icon · ':'默认使用管理器图标 · ')}{en?'PNG or JPEG, up to 8 MB':'PNG 或 JPEG，最大 8 MB'}</small>
    </div>
   </fieldset>}
   <ExportEffects onOpen={locked?undefined:onOpen} state={state} section={section} options={options} controls={controls} delivery={delivery} native={native} disabled={locked}/>
   <div className="export-tools mod-actions">
    <span role="status" data-export-autosave>{error&&unsaved?(en?'Not saved':'未保存'):unsaved||writing?(en?'Saving…':'正在保存…'):(en?'Auto-saved to project workspace':'已自动保存到项目工作副本')}</span>
    {unsaved&&error&&!writing&&<Button size="small" onClick={()=>restore(savedForm)}>{en?'Discard changes':'撤销更改'}</Button>}
    <Button data-check-resources disabled={locked} onClick={diagnose}>{en?'Check resources':'资源诊断'}</Button>
    <Button data-check-project disabled={locked||incomplete} onClick={()=>publish(true)}>{en?'Check export':'检查导出'}</Button>
    <Button data-export-project appearance="primary" disabled={locked||incomplete} onClick={()=>publish()}>{en?'Export Mod':'导出 Mod'}</Button>
   </div>
   {iconStatus&&<p role="status" data-icon-progress>{iconStatus} {iconTask&&<Button size="small" onClick={()=>iconTask.abort(Error(en?'Export cancelled':'已取消导出'))}>{en?'Cancel export':'取消导出'}</Button>}</p>}
   {result?.icon_links!=null&&!result.preview&&<p role="status" data-icon-links>{en?'Verified model-to-icon links':'已校验选模换图记录'} · {result.icon_links}</p>}
   {!!result?.blueprints&&!result.preview&&<p role="status">{en?'Exported blueprints':'已输出蓝图'} {result.blueprints} · 508 × 248 · blueprints.json</p>}
   {error&&<p role="alert" style={{overflowWrap:'anywhere'}}>{error}</p>}
   {!delivery.standalone&&!experiment&&delivery.scope!=='stage'&&
    (error.includes('同路径资源内容冲突')||error.includes('同名声明内容冲突'))&&
    <Button data-resolve-asset-conflict disabled={locked} onClick={()=>{
     setForm(prev=>({...prev,scope:'project',standalone:true}));clear();select('basic');
    }}>{en?'Switch to full project with included assets':'切换为整个项目 · 独立资源'}</Button>}
   <div hidden={section!=='check'}>
   {multi&&<JointReview key={draftKey} project={state.project} locked={locked||incomplete} busy={setBusy}/>}
   {diagnosing&&<p role="status"><LoadingRing/> {en?'Reading local models and textures…':'正在读取本地依赖、模型与贴图…'}</p>}
   {resources&&<ResourceReview report={resources} locked={locked} onOpen={onOpen}/>}
   {busy&&!diagnosing&&crossMode&&<p role="status"><LoadingRing/> {en?'Processing saved assignments…':'正在处理已保存的分配…'}</p>}
   {result?.scope&&<div role="status" className="mod-note" data-mod-result>
    <strong>{result.preview?uiText("检查完成 · 未写入输出目录"):uiText("已导出 Mod")} · {result.enhanced?'原生国家池 + 通用插件增强':'纯原生国家池'}</strong>
    {result.build_number!=null&&!result.preview&&<span style={{overflowWrap:'anywhere'}}>{en?'Version':'版本'} {result.work_version} · {en?'Build':'构建'} {result.build_number} · {new Date(result.built_at).toLocaleString(en?'en-US':'zh-CN')}</span>}
    {result.assets?.prefix&&<span data-asset-result style={{overflowWrap:'anywhere'}}>{en?'Isolated resources':'独立资源隔离'} · {result.assets.prefix} · {result.assets.renamed} {en?'files':'个文件'} · {result.assets.declarations} {en?'declarations':'条声明'} · {result.preview?(en?'Preview':'预检'):'resource_map.json'}</span>}
    {result.selection&&<span>{result.protocol==='027F'?(result.selection.scoped_equipment!=null?'0.9.27 F5.1 · ':'0.9.27 F3.1 · ')+(result.payload_name||result.asset_prefix||result.assets?.prefix||result.protocol_id):'B-2f'} · {result.selection.keep} {en?'allowed entries':'条放行记录'} · {result.selection.groups} {en?'merge groups':'组编成合并规则'}</span>}
    {result.selection?.scoped_equipment!=null&&<span>{result.selection.scoped_equipment} {en?'eligible equipment tiers in the host catalog · filter_tiers.json':'个宿主档位符合过滤范围 · filter_tiers.json'}</span>}
    {result.protocol==='027F'&&!result.preview&&<span>{en?'Author reports · model_catalog.json, host_links.json and export_settings.json':'作者核对表 · 模型分类 model_catalog.json · 宿主链路 host_links.json · 导出设置 export_settings.json'}</span>}
    {result.installer&&<span>{result.preview?uiText("已核对通用插件工具"):uiText("安装与卸载 CMD 位于「通用模型插件」文件夹，勿上传该文件夹。")}</span>}
    {result.scope==='stage'&&<span>{uiText("UTT 美国 ·")} {result.patch.stages} {uiText("个基础装备 ·")} {result.patch.production_icons} {uiText("个生产图标 · 依赖")} {result.dependencies.join('、')}</span>}
    {!result.preview&&<code>{result.patch?.directory||result.path}</code>}
   </div>}
   <LocalMod onBusy={setBusy} onRestore={clear} key={state.project.project_uid} revision={state.project.revision} disabled={locked}
    exported={result?.scope&&!result.preview?(result.patch?.directory||result.path):undefined}/>
   {!result?.cross&&result?.warnings?.map((w:string)=><p role="alert" key={w}>{w}</p>)}
   {result?.assets&&<p>{uiText("独立回读通过 ·")} {result.assets.entities} {uiText("个实体 ·")} {result.assets.icons} {uiText("张图标 ·")} {result.assets.files} {uiText("个资源文件")}</p>}
   {result?.cross&&<div role="status" data-cross-result><strong>{result.models} {uiText("个源型号 ·")} {result.managed} {uiText("条联动分配 ·")} {result.native} {uiText("个原生池 · 其中")} {result.inherited||0} {uiText("条继承")}</strong>
    {!!result.inherited_only&&<p>{uiText("其中")} {result.inherited_only} {uiText("条原生继承参与过滤，不生成图标或名称联动。")}</p>}
    <p>{uiText("未导出")} {result.unmapped_count} {uiText("· 缺图仅模型")} {result.model_only_fallbacks} {uiText("· 转原生")} {result.native_fallbacks}</p>
    {!!result.dependencies?.length&&<p>{uiText("依赖 ·")} {result.dependencies.join('、')}</p>}
    {result.warnings?.map((w:string)=><p role="alert" key={w}>{w}</p>)}
    </div>}
   {result?.cross&&result.preview&&<ExportReview result={result} locked={locked} onOpen={onOpen} onPin={pin}/>}
   </div>
  </div>
  <details hidden={section!=='check'||!advanced} className="card cross-export" data-legacy-export><summary>{uiText("高级工具 · 原生池、单国编译输入与旧版专用补丁")}</summary>
   <details data-native-pools><summary>{uiText("手写原生池与旧项目规则（可选）")}</summary>
    <p>{uiText("手写公共池仅保留资源与条件，权重使用游戏默认值。已分配型号由管理器自动排序。")}</p>
    <textarea className="cross-input" aria-label={uiText("原生池与旧项目规则")} rows={5} disabled={busy||disabled} value={native} onChange={e=>{editNative(e.target.value);clear()}} placeholder={uiText("原生池 = { 作用域 = default 装备 = light_tank_chassis 图标 = { GFX_a GFX_b } }")}/>
   </details>
   <div className="cardhead"><Field label={uiText("接收国家")}><Select disabled={busy||!tags.length} value={country} onChange={e=>{setPrefs({...prefs,country:e.target.value});setResult(null);setError('')}}>
    {tags.map(tag=><option key={tag} value={tag}>{tag}</option>)}
   </Select></Field>
   <Button appearance="primary" disabled={locked||!country} onClick={()=>publish(false,"input")}>{busy&&!crossMode&&<LoadingRing/>}{busy?uiText("正在校验…"):uiText("导出并校验")}</Button>
   {canPatch&&<Button data-export-utt disabled={locked} onClick={()=>publish(false,"024")}>{uiText("生成旧版 UTT 美国专用补丁")}</Button>}</div>
   {canPatch&&<LegacyPatchFilters value={controls} change={changeControls} disabled={busy||disabled}/>}
   <p>{uiText("使用已保存的型号与部署。每次单独生成 equipment.txt、绑定清单及编译结果。按实际部署数量导出。每组三款仅用于 A/B 对照测试。导出不会覆盖游戏或测试包。")}</p>
   {!tags.length && <p>{uiText("请先添加已启用的国家部署。")}</p>}
   {result&&!result.scope&&!result.cross&&<div role="status"><strong>{result.country} · {result.models} {uiText("个型号 ·")} {result.groups} {uiText("组 ·")} {result.cards} {uiText("张卡")}</strong>
   <p>{result.fallback} {uiText("张沿用原版图标，")}{result.multiple} {uiText("张有多个图标候选。可在 bindings.json 中核对。")}</p>
   {result.patch&&<><p data-utt-result>{uiText("UTT 补丁 ·")} {result.patch.total_groups} {uiText("组 ·")} {result.patch.total_cards} {uiText("张卡 ·")} {result.patch.stages} {uiText("个基础装备 ·")} {result.patch.production_icons} {uiText("个生产图标")}</p>
   <p>{uiText("补丁目录与阶段资源清单")}</p><code style={{overflowWrap:'anywhere',userSelect:'text'}}>{result.patch.directory}</code><p>{uiText("管理器输入")}</p></>}
   <code style={{overflowWrap:'anywhere',userSelect:'text'}}>{result.path}</code></div>}
  </details>
 </div>;
}
