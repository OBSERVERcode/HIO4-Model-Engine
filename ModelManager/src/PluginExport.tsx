import {t as uiText} from './i18n';
import {ModOptions,defaults,type Options} from './ModOptions';
import {LocalMod} from './LocalMod';
import {TierSettings} from './TierSettings';
import {ResourceReview} from './ResourceReview';
import {useEffect,useRef,useState} from 'react';
import {PluginControls} from './PluginControls';
import {ExportReview,setTier} from './ExportReview';
import {useUiLanguage} from './i18n';
import {Button,Field,Select,Text} from '@fluentui/react-components';
import {useProjectBridge,type State,type Row} from './api';

type Props={onOpen:(uid:string)=>void;state:State;disabled:boolean;save:(next:State,label:string)=>Promise<unknown>};
export function PluginExport(props:Props){
 const recheck=useRef(false);
 const [form,setForm]=useState(()=>defaults(props.state));
 const id=props.state.project.project_uid;
 useEffect(()=>{setForm(defaults(props.state));recheck.current=false},[id]);
 return <ExportPanel key={props.state.project.revision} {...props} form={form} setForm={setForm} recheck={recheck}/>;
}

function ExportPanel({state,disabled,save,onOpen,recheck,form,setForm}:Props&{form:Options;setForm:(f:Options)=>void;recheck:{current:boolean}}){
 const en=useUiLanguage()==='en';
 const bridge=useProjectBridge();
 const active=new Set(state.models.filter(m=>m.enabled&&!m.deleted).map(m=>m.model_uid));
 const tags=[...new Set<string>(state.deployments.filter(d=>active.has(d.model_uid)&&d.enabled!==false&&!d.deleted&&/^[A-Z0-9]{3}$/.test(d.game_tag)&&d.game_tag!=='GEN').map(d=>d.game_tag))].sort();
 const [country,setCountry]=useState(tags.includes('USA')?'USA':tags[0]||'');
 const [busy,setBusy]=useState(false);
 const [diagnosing,setDiagnosing]=useState(false);
 const [resources,setResources]=useState<Row>();
 async function diagnose(){
  setBusy(true);setCross(true);setDiagnosing(true);setError('');setResources(undefined);setResult(null);
  try{setResources(await bridge<Row>('project_resources',{revision:state.project.revision}))}
  catch(e){setError(e instanceof Error?e.message:String(e))}
  finally{setBusy(false);setDiagnosing(false)}
 }
 const [result,setResult]=useState<Row|null>(null);
 const [error,setError]=useState('');
 const [native,editNative]=useState<string>(state.project.cross_native||'');
 const [controls,setControls]=useState<Row>(state.project.plugin_controls||{});
 const profile=state.project.model_import?.host_kind||'vanilla';
 const original={format:state.project.model_import?.name_format??'[year] {name}',formatCards:!!state.project.model_import?.format_cards,rules:state.project.tier_inheritance?.[profile]||[]};
 const [options,setOptions]=useState<Row>(original);
 const changed=JSON.stringify(options)!==JSON.stringify(original)||native!==(state.project.cross_native||'')||JSON.stringify(controls)!==JSON.stringify(state.project.plugin_controls||{});
 const [crossMode,setCross]=useState(false);
 async function saveSettings(){
  setBusy(true);setError('');setCross(true);setResult(null);
  try{
    if(new Set(options.rules.map((r:Row)=>r.tag+'|'+r.role)).size!==options.rules.length)throw Error('同一接收国和科技路线只能有一条规则');
    await save({...state,project:{...state.project,cross_native:native,plugin_controls:controls,export_settings:delivery,
      tier_inheritance:{...state.project.tier_inheritance,[profile]:options.rules},
      model_import:{...state.project.model_import,name_format:options.format,format_cards:options.formatCards}}},'保存导出设置')
  }
  catch(e){setError(e instanceof Error?e.message:String(e))}
  finally{setBusy(false)}
 }
 const canPatch=country==='USA'&&state.project.model_import?.host_kind==='utt';
 useEffect(()=>{
  if(recheck.current){
   recheck.current=false;
   void publish(true);
  }
 },[]);
 async function pin(uid:string,c:Parameters<typeof setTier>[2],value:string){
  if(busy||disabled||changed)return;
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
 const delivery=multi?{...form,scope:'project',installer:false}:experiment?{...form,scope:'project',standalone:false,installer:false}:form;
 const locked=disabled||busy||changed;
 const incomplete=!form.name.trim()||!form.version.trim();
 async function publish(preview_only=false,legacy?:'input'|'024'){
  setCross(!legacy);setResources(undefined);setBusy(true);setError('');setResult(null);
  const request=legacy?{country,utt:legacy==='024'}:{mod:{...delivery,installer:delivery.mode==='enhanced'&&delivery.installer},preview_only};
  try{setResult(await bridge<Row>('plugin_export',{...request,revision:state.project.revision}));}
  catch(e){setError(e instanceof Error?e.message:String(e));}
  finally{setBusy(false);}
 }
 return <>
  <div className="pagehead"><div><Text size={700} weight="semibold">{en?'Export Mod':'Mod 导出'}</Text><p>{en?'Export the saved project. Upload only the folder containing descriptor.mod.':'根据已保存的项目生成 Mod。上传工坊时只选 mod 下含 descriptor.mod 的作品文件夹。'}</p></div></div>
  <div className="card cross-export">
   <ModOptions multi={multi} experiment={experiment} value={delivery} update={delta=>{setForm({...form,...delta});setResult(null);setError('');setResources(undefined)}} disabled={disabled||busy} utt={profile==='utt'} host={profile}/>
   <div className="export-tools mod-actions">
    <Button data-save-mod-settings disabled={disabled||busy||incomplete} onClick={saveSettings}>{en?'Save export settings to project':'将导出设置保存到项目'}</Button>
    <Button data-check-resources disabled={locked} onClick={diagnose}>{en?'Check resources':'资源诊断'}</Button>
    <Button data-check-project disabled={locked||incomplete} onClick={()=>publish(true)}>{en?'Check export':'检查导出'}</Button>
    <Button data-export-project appearance="primary" disabled={locked||incomplete} onClick={()=>publish()}>{en?'Export Mod':'导出 Mod'}</Button>
   </div>
   {diagnosing&&<p role="status">{en?'Reading local models and textures…':'正在读取本地依赖、模型与贴图…'}</p>}
   {resources&&<ResourceReview report={resources} locked={disabled||busy||changed} onOpen={onOpen}/>}
   {busy&&!diagnosing&&crossMode&&<p role="status">{en?'Processing saved assignments…':'正在处理已保存的分配…'}</p>}
   {error&&<p role="alert">{error}</p>}
   {result?.scope&&<div role="status" className="mod-note" data-mod-result>
    <strong>{result.preview?uiText("检查完成 · 未写入输出目录"):uiText("已导出 Mod")} · {result.enhanced?'原生国家池 + 通用插件增强':'纯原生国家池'}</strong>
    {result.selection&&<span>{result.protocol==='027F'?'0.9.27 F4 · '+result.work_id:'B-2f'} · {result.selection.keep} {en?'allowed entries':'条放行记录'} · {result.selection.groups} {en?'merge groups':'组编成合并规则'}</span>}
    {result.protocol==='027F'&&!result.preview&&<span>{en?'Author reports · model_catalog.json, host_links.json and export_settings.json':'作者核对表 · 模型分类 model_catalog.json · 宿主链路 host_links.json · 导出设置 export_settings.json'}</span>}
    {result.installer&&<span>{result.preview?uiText("已核对通用插件工具"):uiText("安装与卸载 CMD 位于「通用模型插件」文件夹，勿上传该文件夹。")}</span>}
    {result.scope==='stage'&&<span>{uiText("UTT 美国 ·")} {result.patch.stages} {uiText("个基础装备 ·")} {result.patch.production_icons} {uiText("个生产图标 · 依赖")} {result.dependencies.join('、')}</span>}
    {!result.preview&&<code>{result.patch?.directory||result.path}</code>}
   </div>}
   <LocalMod key={state.project.project_uid} revision={state.project.revision} disabled={disabled||busy}
    exported={result?.scope&&!result.preview?(result.patch?.directory||result.path):undefined}/>
   {(result?.scope==='stage'||result?.selection)&&result.warnings?.map((w:string)=><p role="alert" key={w}>{w}</p>)}
   {result?.assets&&<p>{uiText("独立回读通过 ·")} {result.assets.entities} {uiText("个实体 ·")} {result.assets.icons} {uiText("张图标 ·")} {result.assets.files} {uiText("个资源文件")}</p>}
   <div className="export-settings">
   <TierSettings state={state} options={options} set={v=>{setOptions(v);setResult(null);setError('')}} disabled={disabled||busy}/>
   <PluginControls value={controls} disabled={busy||disabled} utt={state.project.model_import?.host_kind==='utt'}
     change={next=>{setControls(next);setResult(null);setError('')}}/>
   </div>
   {changed&&<div className="export-tools settings-save">
    <Button data-save-controls size="small" appearance="primary" disabled={disabled||busy} onClick={saveSettings}>{en?'Save export settings':'保存导出设置'}</Button>
    <Button size="small" disabled={disabled||busy} onClick={()=>{setForm(defaults(state));setOptions(original);setControls(state.project.plugin_controls||{});editNative(state.project.cross_native||'');setError('')}}>{en?'Discard changes':'撤销未保存'}</Button>
   </div>}

   {result?.cross&&<div role="status" data-cross-result><strong>{result.models} {uiText("个源型号 ·")} {result.managed} {uiText("条联动分配 ·")} {result.native} {uiText("个原生池 · 其中")} {result.inherited||0} {uiText("条继承")}</strong>
    {!!result.inherited_only&&<p>{uiText("其中")} {result.inherited_only} {uiText("条原生继承参与过滤，不生成图标或名称联动。")}</p>}
    <p>{uiText("未导出")} {result.unmapped_count} {uiText("· 缺图仅模型")} {result.model_only_fallbacks} {uiText("· 转原生")} {result.native_fallbacks}</p>
    {!!result.dependencies?.length&&<p>{uiText("依赖 ·")} {result.dependencies.join('、')}</p>}
    {result.warnings?.map((w:string)=><p role="alert" key={w}>{w}</p>)}
    </div>}
   {result?.cross&&result.preview&&<ExportReview result={result} locked={busy||disabled||changed} onOpen={onOpen} onPin={pin}/>}
  </div>
  <details className="card cross-export" data-legacy-export><summary>{uiText("高级工具 · 原生池、单国编译输入与旧版专用补丁")}</summary>
   <details data-native-pools><summary>{uiText("手写原生池与旧项目规则（可选）")}</summary>
    <p>{uiText("手写公共池仅保留资源与条件，权重使用游戏默认值。已分配型号由管理器自动排序。")}</p>
    <textarea className="cross-input" aria-label={uiText("原生池与旧项目规则")} rows={5} disabled={busy||disabled} value={native} onChange={e=>{editNative(e.target.value);setResult(null)}} placeholder={uiText("原生池 = { 作用域 = default 装备 = light_tank_chassis 图标 = { GFX_a GFX_b } }")}/>
   </details>
   <div className="cardhead"><Field label={uiText("接收国家")}><Select disabled={busy||!tags.length} value={country} onChange={e=>{setCountry(e.target.value);setResult(null);setError('')}}>
    {tags.map(tag=><option key={tag} value={tag}>{tag}</option>)}
   </Select></Field>
   <Button appearance="primary" disabled={disabled||busy||!country} onClick={()=>publish(false,"input")}>{busy?uiText("正在校验…"):uiText("导出并校验")}</Button>
   {canPatch&&<Button data-export-utt disabled={disabled||busy||changed} onClick={()=>publish(false,"024")}>{uiText("生成旧版 UTT 美国专用补丁")}</Button>}</div>
   <p>{uiText("使用已保存的型号与部署。每次单独生成 equipment.txt、绑定清单及编译结果。按实际部署数量导出。每组三款仅用于 A/B 对照测试。导出不会覆盖游戏或测试包。")}</p>
   {!tags.length && <p>{uiText("请先添加已启用的国家部署。")}</p>}
   {result&&!result.scope&&!result.cross&&<div role="status"><strong>{result.country} · {result.models} {uiText("个型号 ·")} {result.groups} {uiText("组 ·")} {result.cards} {uiText("张卡")}</strong>
   <p>{result.fallback} {uiText("张沿用原版图标，")}{result.multiple} {uiText("张有多个图标候选。可在 bindings.json 中核对。")}</p>
   {result.patch&&<><p data-utt-result>{uiText("UTT 补丁 ·")} {result.patch.total_groups} {uiText("组 ·")} {result.patch.total_cards} {uiText("张卡 ·")} {result.patch.stages} {uiText("个基础装备 ·")} {result.patch.production_icons} {uiText("个生产图标")}</p>
   <p>{uiText("补丁目录与阶段资源清单")}</p><code style={{overflowWrap:'anywhere',userSelect:'text'}}>{result.patch.directory}</code><p>{uiText("管理器输入")}</p></>}
   <code style={{overflowWrap:'anywhere',userSelect:'text'}}>{result.path}</code></div>}
  </details>
 </>;
}
