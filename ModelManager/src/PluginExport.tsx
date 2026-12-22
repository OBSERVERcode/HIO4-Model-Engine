import {JointReview} from './JointReview';
import {useSaveHandler,useSpace} from './ProjectTabs';
import {PanelHistory} from './ProjectHistory';
import {useContext,useLayoutEffect} from 'react';
import {useProjectId} from './api';
import {ExportPresets} from './ExportPresets';
import {ExportEffects} from './ExportEffects';
import {NamePattern} from './NamePattern';
import {ExportSwitch} from './ExportSwitch';
import './exportWorkspace.css';
import {t as uiText} from './i18n';
import {ModOptions,defaults,type Options} from './ModOptions';
import {LocalMod} from './LocalMod';
import {TierSettings} from './TierSettings';
import {ProjectTitlePatterns,titleSettings} from './NamePattern';
import {ResourceReview} from './ResourceReview';
import {useEffect,useRef,useState} from 'react';
import {PluginControls,DesignerControls,LegacyPatchFilters} from './PluginControls';
import {ExportReview,setTier} from './ExportReview';
import {useUiLanguage} from './i18n';
import {Button,Field,Select,Text} from '@fluentui/react-components';
import {useProjectBridge,type State,type Row} from './api';

// SQLite returns sorted object keys. Loading an identical preset must stay clean.
function signature(value:Row){
 return JSON.stringify(value,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?
  Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v);
}
type Props={confirmSaved:()=>Promise<void>;assetPrefix?:string|null;onOpen:(uid:string)=>void;state:State;disabled:boolean;save:(next:State,label:string,checkpoint?:boolean)=>Promise<unknown>};
export function PluginExport(props:Props){
 const recheck=useRef(false);
 const [section,select]=useState('basic');
 const id=props.state.project.project_uid;
 useEffect(()=>{select('basic');recheck.current=false},[id]);
 return <ExportPanel key={props.state.project.revision} {...props} section={section} select={select} recheck={recheck}/>;
}

function ExportPanel({assetPrefix,state,disabled,save,onOpen,recheck,section,select,confirmSaved}:Props&{section:string;select:(key:string)=>void;recheck:{current:boolean}}){
 const [form,setForm]=useState(()=>defaults(state));
 const {fileAction,busy:workspaceBusy}=useSpace();
 const id=useProjectId();
 const report=useContext(PanelHistory);
 const en=useUiLanguage()==='en';
 const bridge=useProjectBridge();
 const active=new Set(state.models.filter(m=>m.enabled&&!m.deleted).map(m=>m.model_uid));
 const tags=[...new Set<string>(state.deployments.filter(d=>active.has(d.model_uid)&&d.enabled!==false&&!d.deleted&&/^[A-Z0-9]{3}$/.test(d.game_tag)&&d.game_tag!=='GEN').map(d=>d.game_tag))].sort();
 const [country,setCountry]=useState(tags.includes('USA')?'USA':tags[0]||'');
 const [busy,setBusy]=useState(false);
 const [diagnosing,setDiagnosing]=useState(false);
 const [resources,setResources]=useState<Row>();
 async function diagnose(){
  select('check');setBusy(true);setCross(true);setDiagnosing(true);setError('');setResources(undefined);setResult(null);
  try{setResources(await bridge<Row>('project_resources',{revision:state.project.revision}))}
  catch(e){setError(e instanceof Error?e.message:String(e))}
  finally{setBusy(false);setDiagnosing(false)}
 }
 const [result,setResult]=useState<Row|null>(null);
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
 },[]);
 async function pin(uid:string,c:Parameters<typeof setTier>[2],value:string){
  if(busy||disabled||unsaved)return;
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
 const normalize=(input:Options)=>multi?{...input,scope:'project',installer:false}:experiment?{...input,scope:'project',standalone:false,installer:false}:input;
 const delivery=normalize(form);
 const changeControls=(next:Row)=>{setControls(next);clear()};
 const unsaved=changed||JSON.stringify(delivery)!==JSON.stringify(normalize(defaults(state)));
 const locked=disabled||busy||workspaceBusy||unsaved;
 const incomplete=!form.name.trim()||!form.version.trim();
 const data={form,controls,options,native};
 function clear(){setResult(null);setResources(undefined);setError('')}
 function restore(d:typeof data){
  setForm(d.form);setControls(d.controls);setOptions(d.options);editNative(d.native);clear();
 }
 const draftKey=JSON.stringify(data);
 useLayoutEffect(()=>{
  report({scope:'export',value:data,dirty:unsaved,busy,apply:restore});
  return ()=>report(undefined);
 },[report,draftKey,busy,unsaved]);
 function payload(){
    if(incomplete)throw Error(en?'Enter the Mod name and version.':'请填写作品名称和版本。');
    if(new Set(options.rules.map((r:Row)=>r.tag+'|'+r.role)).size!==options.rules.length)throw Error('同一接收国和科技路线只能有一条规则');
    return {...state,project:{...state.project,...options.titles,cross_native:native,plugin_controls:controls,export_settings:delivery,
      tier_inheritance:{...state.project.tier_inheritance,[profile]:options.rules},
      tier_preferences:{...state.project.tier_preferences,[profile]:options.preferences},
      model_import:{...state.project.model_import,name_format:options.format,format_cards:options.formatCards}}}
 }
 useSaveHandler('draft',async copy=>{
  if(disabled||busy)throw Error(en?'Finish the current operation first.':'请先完成当前操作。');
  setError('');
  try{
   const next=unsaved?payload():undefined;
   if(copy)return {revision:state.project.revision,state:next};
   if(next)await save(next,'保存导出设置',true);
   else await confirmSaved();
   return true;
  }catch(e){setError(e instanceof Error?e.message:String(e));throw e}
 });
 const sections=[['basic',en?'Basics':'基本设置'],['rules',en?'Model rules':'模型规则'],['titles',en?'Names & display':'名称与显示'],['check',en?'Review & export':'检查与导出']];
 const changeOptions=(v:Row)=>{setOptions(v);clear()};
 async function publish(preview_only=false,legacy?:'input'|'024'){
  select('check');setCross(!legacy);setResources(undefined);setBusy(true);setError('');setResult(null);
  const request=legacy?{country,utt:legacy==='024'}:{mod:{...delivery,installer:delivery.mode==='enhanced'&&delivery.installer},preview_only};
  try{setResult(await bridge<Row>('plugin_export',{...request,revision:state.project.revision}));}
  catch(e){setError(e instanceof Error?e.message:String(e));}
  finally{setBusy(false);}
 }
 return <div data-export-page data-project-dirty={unsaved} data-project-busy={busy} inert={workspaceBusy}>
  <div className="pagehead"><div><Text size={700} weight="semibold">{en?'Export Mod':'Mod 导出'}</Text><p>{en?'Export the saved project. Upload only the folder containing descriptor.mod.':'根据已保存的项目生成 Mod。上传工坊时只选 mod 下含 descriptor.mod 的作品文件夹。'}</p></div></div>
  <div className="card cross-export">
   <nav className="export-sections" aria-label={en?'Export settings':'导出设置'}>
    {sections.map(([key,label])=><button type="button" key={key} data-export-section={key} aria-pressed={section===key} onClick={()=>select(key)}>{label}</button>)}
   </nav>
   <ExportPresets revision={state.project.revision} host={profile} form={delivery} controls={controls} options={options} disabled={disabled||busy}
     apply={d=>restore({...d,native})}/>
   <div hidden={section!=='basic'}>
   <ModOptions assetPrefix={assetPrefix} multi={multi} experiment={experiment} value={delivery} update={delta=>{setForm({...form,...delta});setResult(null);setError('');setResources(undefined)}} disabled={disabled||busy} utt={profile==='utt'} host={profile}/>
   </div>
   <div hidden={section!=='rules'}><div className="export-settings">
    <div className="export-stack"><TierSettings state={state} options={options} set={changeOptions} disabled={disabled||busy}/></div>
    <PluginControls state={state} value={controls} disabled={busy||disabled} change={changeControls}/>
   </div></div>
   <div hidden={section!=='titles'}><div className="export-settings">
    <div className="export-stack">
     <section className="settings-block" data-format-settings>
      <header><ExportSwitch label={en?'Format model names':'模型名称格式'} checked={options.formatCards} disabled={disabled||busy} onChange={formatCards=>changeOptions({...options,formatCards})}/></header>
      <div className="setting-body">
       <NamePattern kind="model" label={en?'Naming pattern':'命名规则'} disabled={disabled||busy} value={options.format} change={format=>changeOptions({...options,format})}/>
       <small>{en?'For linked cards without individual names.':'应用到联动卡，手填名称优先。'}</small>
      </div>
     </section>
     <DesignerControls value={controls} disabled={busy||disabled} change={changeControls}/>
    </div>
    <ProjectTitlePatterns value={options.titles} disabled={busy||disabled} change={titles=>changeOptions({...options,titles})}/>
   </div></div>
   <ExportEffects onOpen={locked?undefined:onOpen} state={state} section={section} options={options} controls={controls} delivery={delivery} native={native} disabled={busy||disabled}/>
   <div className="export-tools mod-actions">
    {unsaved&&<><span className="dirty-export">{en?'Unsaved settings':'设置未保存'}</span>
    <Button size="small" disabled={disabled||busy} onClick={()=>{restore({form:defaults(state),options:original,controls:state.project.plugin_controls||{},native:state.project.cross_native||''})}}>{en?'Discard changes':'撤销更改'}</Button></>}
    <Button data-save-mod-settings data-save-controls={unsaved||undefined} appearance={unsaved?"primary":"secondary"} disabled={disabled||busy||incomplete} onClick={()=>void fileAction(id,'save')}>{en?'Save settings':'保存导出设置'}</Button>
    <Button data-check-resources disabled={locked} onClick={diagnose}>{en?'Check resources':'资源诊断'}</Button>
    <Button data-check-project disabled={locked||incomplete} onClick={()=>publish(true)}>{en?'Check export':'检查导出'}</Button>
    <Button data-export-project appearance="primary" disabled={locked||incomplete} onClick={()=>publish()}>{en?'Export Mod':'导出 Mod'}</Button>
   </div>
   {error&&<p role="alert">{error}</p>}
   <div hidden={section!=='check'}>
   {multi&&<JointReview key={draftKey} project={state.project} locked={locked||incomplete} busy={setBusy}/>}
   {diagnosing&&<p role="status">{en?'Reading local models and textures…':'正在读取本地依赖、模型与贴图…'}</p>}
   {resources&&<ResourceReview report={resources} locked={locked} onOpen={onOpen}/>}
   {busy&&!diagnosing&&crossMode&&<p role="status">{en?'Processing saved assignments…':'正在处理已保存的分配…'}</p>}
   {result?.scope&&<div role="status" className="mod-note" data-mod-result>
    <strong>{result.preview?uiText("检查完成 · 未写入输出目录"):uiText("已导出 Mod")} · {result.enhanced?'原生国家池 + 通用插件增强':'纯原生国家池'}</strong>
    {result.assets?.prefix&&<span data-asset-result style={{overflowWrap:'anywhere'}}>{en?'Isolated resources':'独立资源隔离'} · {result.assets.prefix} · {result.assets.renamed} {en?'files':'个文件'} · {result.assets.declarations} {en?'declarations':'条声明'} · {result.preview?(en?'Preview':'预检'):'resource_map.json'}</span>}
    {result.selection&&<span>{result.protocol==='027F'?(result.selection.scoped_equipment!=null?'0.9.27 F5 · ':'0.9.27 F4 · ')+result.work_id:'B-2f'} · {result.selection.keep} {en?'allowed entries':'条放行记录'} · {result.selection.groups} {en?'merge groups':'组编成合并规则'}</span>}
    {result.selection?.scoped_equipment!=null&&<span>{result.selection.scoped_equipment} {en?'eligible equipment tiers in the host catalog · filter_tiers.json':'个宿主档位符合过滤范围 · filter_tiers.json'}</span>}
    {result.protocol==='027F'&&!result.preview&&<span>{en?'Author reports · model_catalog.json, host_links.json and export_settings.json':'作者核对表 · 模型分类 model_catalog.json · 宿主链路 host_links.json · 导出设置 export_settings.json'}</span>}
    {result.installer&&<span>{result.preview?uiText("已核对通用插件工具"):uiText("安装与卸载 CMD 位于「通用模型插件」文件夹，勿上传该文件夹。")}</span>}
    {result.scope==='stage'&&<span>{uiText("UTT 美国 ·")} {result.patch.stages} {uiText("个基础装备 ·")} {result.patch.production_icons} {uiText("个生产图标 · 依赖")} {result.dependencies.join('、')}</span>}
    {!result.preview&&<code>{result.patch?.directory||result.path}</code>}
   </div>}
   <LocalMod key={state.project.project_uid} revision={state.project.revision} disabled={locked}
    exported={result?.scope&&!result.preview?(result.patch?.directory||result.path):undefined}/>
   {(result?.scope==='stage'||result?.selection)&&result.warnings?.map((w:string)=><p role="alert" key={w}>{w}</p>)}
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
  <details hidden={section!=='check'} className="card cross-export" data-legacy-export><summary>{uiText("高级工具 · 原生池、单国编译输入与旧版专用补丁")}</summary>
   <details data-native-pools><summary>{uiText("手写原生池与旧项目规则（可选）")}</summary>
    <p>{uiText("手写公共池仅保留资源与条件，权重使用游戏默认值。已分配型号由管理器自动排序。")}</p>
    <textarea className="cross-input" aria-label={uiText("原生池与旧项目规则")} rows={5} disabled={busy||disabled} value={native} onChange={e=>{editNative(e.target.value);clear()}} placeholder={uiText("原生池 = { 作用域 = default 装备 = light_tank_chassis 图标 = { GFX_a GFX_b } }")}/>
   </details>
   <div className="cardhead"><Field label={uiText("接收国家")}><Select disabled={busy||!tags.length} value={country} onChange={e=>{setCountry(e.target.value);setResult(null);setError('')}}>
    {tags.map(tag=><option key={tag} value={tag}>{tag}</option>)}
   </Select></Field>
   <Button appearance="primary" disabled={locked||!country} onClick={()=>publish(false,"input")}>{busy?uiText("正在校验…"):uiText("导出并校验")}</Button>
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
