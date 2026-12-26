import {ExportSwitch,GroupSwitch} from './ExportSwitch';
import {PrefixFields,prefixPreview,workAuthor,type Prefixes} from './PrefixFields';
import {Button,Field,Input,Select,Textarea,Text} from '@fluentui/react-components';
import PathField from './PathField';
import {useUiLanguage} from './i18n';
import type {State} from './api';

export function hasStages({project:p}:State):boolean{
 return p.model_import?.host_kind==='utt'&&Object.keys(p.interface_configs||{}).some(k=>k.startsWith('utt/USA/')&&p.interface_configs[k]?.科技?.模型&&p.interface_configs[k]?.生产?.模型);
}
export function defaults(state:State){
 const p=state.project;
 const shared=state.models.some(m=>!m.deleted&&m.enabled&&m.cross_rules?.length);
 const stages=hasStages(state);
 const saved=p.export_settings||{};
 const multi=p.plugin_controls?.multi027;
 const scope=saved.scope==='project'||saved.scope==='shared'||(stages&&saved.scope==='stage')
   ?String(saved.scope):multi?'project':shared?'shared':stages?'stage':'project';
 return {scope,mode:saved.mode==='native'&&scope!=='stage'?'native':'enhanced',
  standalone:scope==='project'&&(saved.standalone??(p.model_import?.package_mode==='standalone'))===true,
  name:String(saved.name??p.mod_name??p.name),version:String(saved.version??p.mod_version??'1.0'),author:workAuthor(p),
  intro:String(saved.intro||''),cover:String(saved.cover||''),folder:String(saved.folder||''),
  installer:saved.installer!==false,instructions:saved.instructions!==false};
}
export type Options=ReturnType<typeof defaults>;

export function ModOptions({stageReady,prefixes,changePrefix,showPrefixes,onHostSettings,unsaved,value:v,update,disabled,utt,host,multi=false,experiment=false}:{
 stageReady:boolean;prefixes:Prefixes;changePrefix:(key:keyof Prefixes,value:string)=>void;showPrefixes:boolean;
 onHostSettings:()=>void;unsaved:boolean;multi?:boolean; experiment?:boolean;
 value:Options;update:(delta:Partial<Options>)=>void;disabled:boolean;utt:boolean;host:string
}){
 const en=useUiLanguage()==='en';
 const stage=v.scope==='stage', enhanced=v.mode==='enhanced';
 const preview=showPrefixes?prefixPreview(host,prefixes,v.author,en):undefined;
 return <fieldset className="mod-delivery" disabled={disabled}>
  <div className="mod-fields">
   <Field label={en?'Mod name':'作品名称'} required><Input data-mod-name maxLength={128} value={v.name} onChange={(_,d)=>update({name:d.value})}/></Field>
   <Field label={en?'Version':'作品版本'} required><Input maxLength={32} value={v.version} onChange={(_,d)=>update({version:d.value})}/></Field>
   <Field label={en?'Author':'作者'}><Input data-mod-author maxLength={128} value={v.author} onChange={(_,d)=>update({author:d.value})}/></Field>
  </div>
  <PathField directory label={en?'Destination · blank for default':'输出目录 · 留空使用默认位置'} value={v.folder} onChange={folder=>update({folder})}/>
  <small>{en?'Export replaces the whole output, including manual edits. Local Mod keeps 3 previous exports plus locked versions.':'再次导出将整份覆盖，手动改动也会被替换。“本地 Mod”自动保留最近 3 个旧版，锁定版另存。'}</small>
  <div className="mod-fields">
   <Field label={en?'Assignments':'导出范围'}><Select disabled={experiment||multi} data-mod-scope value={v.scope} onChange={(_,d)=>{if(d.value!=='stage'||(stageReady&&enhanced))update({scope:d.value,standalone:false})}}>
    <option value="project">{en?'Project · domestic and shared':'整个项目 · 本国与共享分配'}</option>
    <option value="shared">{en?'Shared models only':'仅共享型号 · 含启用国家与范围'}</option>
    {utt&&<option value="stage" disabled={!enhanced||!stageReady}>{en?'UTT USA · research and production':'UTT 美国 · 科研与生产阶段'}</option>}
   </Select></Field>
   <Field label={en?'Mod type':'Mod 类型'}><Select data-mod-mode value={v.mode} onChange={(_,d)=>update({mode:d.value})}>
    <option value="enhanced">{en?'Plugin enhanced':'插件增强 Mod'}</option><option value="native" disabled={stage}>{en?'Native only':'纯原生 Mod'}</option>
   </Select></Field>
   <Field label={en?'Assets':'资源方式'}><Select disabled={experiment} data-mod-assets value={v.standalone?'copy':'reference'} onChange={(_,d)=>update({standalone:d.value==='copy'})}>
    <option value="reference">{stage||experiment?(en?'Reference source Mods':'引用来源 Mod'):(en?'Reference files · rebuild definitions':'引用物理文件 · 重建定义')}</option>
    <option data-export-independent value="copy" disabled={v.scope!=='project'}>{en?'Include assets · project only':'独立资源 · 仅整个项目'}</option>
   </Select></Field>
  </div>
  {utt&&!stageReady&&!multi&&<small>{en?'Assign both research and production models for a USA equipment entry to enable stages.':'请先为同一美国装备配置科技和生产模型，再选择阶段导出。'}</small>}
  {enhanced&&!stage&&!experiment&&<small data-icon-link-help>{en?'Model selection updates the icon by default for linked entries with artwork. Model filtering is optional.':'有对应图标的联动型号默认开启选模换图，无需开启模型过滤。'}</small>}
  <details className="mod-help"><summary>{en?'Host and asset settings':'宿主与资源设置'} · {preview?.error?(en?'Check prefixes':'请检查前缀'):preview?.output||host.toUpperCase()}</summary><div className="mod-note">
   <div className="actions">
    <Text weight="semibold">{en?'Technology host':'科技宿主'} · {host.toUpperCase()}</Text>
    <Button size="small" data-edit-host disabled={disabled||unsaved} onClick={onHostSettings}>{en?'Change host':'更改宿主'}</Button>
    {unsaved&&<small>{en?'Wait for settings to save before switching hosts.':'设置保存完成后可更换宿主。'}</small>}
   </div>
   <span>{en?'The host determines equipment and technology years. Review assignments and re-export after switching.':'宿主决定装备和科技年份。更换后请核对分配并重新导出。'}</span>
   {showPrefixes&&<PrefixFields host={host} author={v.author} value={prefixes} change={changePrefix} standalone={v.standalone}/>}
   <span>{enhanced?(en?'Native pools work without the plugin. One shared plugin reads the enabled Mods.':'无插件时使用原生国家池。所有作品共用一个通用模型插件，按启用顺序读取各自的联动规则。'):(en?'Includes native pools and localisation only.':'保留原生国家池和本地化，不生成插件联动数据。')}</span>
   {multi&&<span>{en?'Default name formats control research, blank production cards and equipment types.':'在下方“项目默认名称格式”编辑科研名、空白生产卡和装备类型。单项名称可在游戏界面配置中修改。'}</span>}
   {utt&&!multi&&<span>{stage?(en?'Uses saved USA stage settings.':'使用已保存的美国科技、生产和设计器设置。同一项目只启用一种导出。'):(en?'Stage tables require enhanced UTT USA export.':'科研和生产阶段表仅在插件增强的 UTT 美国范围生成。')}</span>}
  </div></details>
   {v.standalone?<span>
    {en?'Copied files and declarations use this prefix. Keep the host and required DLC. Check asset permissions.':'复制的资源文件和声明使用此前缀。仍需科技宿主和相关 DLC，请确认素材授权。'}
   </span>:<span data-asset-reference>{stage||experiment?(en?'Preserve source and host names. Keep the required Mods enabled.':'保留宿主和来源资源的原名与路径，请启用依赖 Mod。'):(en?'Preserve source file paths. Rebuild declarations with this prefix. Keep all providers enabled.':'依赖文件保留原名与路径，重建的声明使用此前缀。请启用所有资源提供方。')}</span>}
  <details><summary>{en?'Mod description':'作品简介'}</summary>
   <Field label={en?'Description · saved with author notes':'简介 · 与作者信息一同保存到作品说明.txt'}><Textarea rows={3} maxLength={5000} value={v.intro} onChange={(_,d)=>update({intro:d.value})}/></Field>
  </details>
  <div className="delivery-options">
   {experiment&&<small>{en?'B-2f · reference export. Requires the separate test plugin.':'B-2f 仅引用来源，使用单独安装的测试插件。'}</small>}
   {enhanced&&!experiment&&<small>{en?'New exports use hoi4/. Update the plugin before using model links.':'新导出使用 hoi4 目录。使用模型联动前请更新插件。'}</small>}
   {multi&&<small>{en?'Use F3.1 for model links. Tier and category filters require F5.1. No installer included.':'基础联动使用 F3.1，分档和分类屏蔽需要 F5.1。当前导出不附安装工具。'}</small>}
   {enhanced&&!multi&&!experiment&&<>
    <GroupSwitch label={en?'All extras':'全部附加文件'} data-extras-all values={[v.installer,v.instructions]} onChange={on=>update({installer:on,instructions:on})}/>
    <ExportSwitch label={en?'Plugin setup tools':'附带插件安装与卸载工具'} data-mod-tools checked={v.installer} onChange={installer=>update({installer})}/>
   </>}
   <ExportSwitch label={en?'Installation guide':'生成安装说明'} checked={v.instructions} onChange={instructions=>update({instructions})}/>
  </div>
  {enhanced&&v.installer&&<small>{en?'Only included when there are linked assignments. No automatic installation.':'有联动数据时才附带工具。已装同版插件的玩家无需重复安装。导出不会修改游戏。'}</small>}
 </fieldset>;
}
