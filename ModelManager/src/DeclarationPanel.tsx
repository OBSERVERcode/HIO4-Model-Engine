import {useIllustratedImport} from './illustratedImport';
import {t as uiText} from './i18n';
import type {ImportPane} from './ModelImportDialog';
import {TextureImage} from './ImportTextures';
import {localizeMessage, t} from './i18n';
import FieldReference from './FieldReference';
import FieldHelp from './FieldHelp';
import {useEffect,useState} from 'react';
import {Button,DialogContent,DialogActions,Field,Input,Textarea,Text,Spinner,Switch} from '@fluentui/react-components';
import Select from './SearchSelect';
import PathField from './PathField';
import AssetPreview from './AssetPreview';
import AnimationFiles from './AnimationFiles';
import MultiFileField from './MultiFileField';
import {useProjectBridge,type Row,type Snapshot} from './api';

const modes:Record<string,string>={base:'网格声明',reuse:'完整复用',retexture:'换贴图',attachment:'增加挂件',animated:'骨骼动画'};
const fieldNames:Record<string,string>={mesh:'主网格 .mesh',diffuse:'颜色贴图 DDS / TGA',normal:'法线贴图 DDS / TGA',specular:'高光贴图 DDS / TGA',attachment:'附件网格或 Entity',preview:'预览文件 GLB / OBJ'};
const labelFields:Record<string,string>={"资源组名称": "name_en", "模型作者": "author", "来源 Mod": "origin_mod", "资源来源备注": "notes", "复用已有外观": "base_appearance_uid", "材质槽 / meshsettings 名称": "material_slot", "挂点 locator": "locator", "源 Entity 名称": "source_entity", "源编号": "legacy_source_id", "源符号": "legacy_source_stem"};
const marked=(label:string,required=false)=><span>{labelFields[label]?<FieldHelp field={labelFields[label]} label={t(label)}/>:t(label)} {required&&<span className="field-required">{t("必填")}</span>}</span>;

export default function DeclarationPanel({active,busy,setBusy,onClose,revision,onImported,snapshot,model,toScene}:ImportPane&{toScene:(r:Row)=>void}){
 const bridge=useProjectBridge();
 const illustrated=useIllustratedImport();
 const[config,setConfig]=useState<Row>({mode:'base',files:{},animations:[],declaration_files:[]});
 const[sourceMode,setSourceMode]=useState<'directory'|'files'>('directory');
 const[errors,setErrors]=useState<Record<string,string>>({}),[error,setError]=useState('');
 useEffect(()=>{const appearance=snapshot.state.appearances.find(a=>a.appearance_uid===model?.appearance_uid);const recipe=appearance?.recipe||{};const resources=snapshot.state.resources.filter(r=>r.source_uid===appearance?.source_uid);const resourcePath=(uid:string)=>resources.find(r=>r.resource_uid===uid)?.original_path||'';const savedFiles=recipe.files||Object.fromEntries(Object.entries(appearance?.file_slots||{}).map(([key,uid])=>[key,resourcePath(String(uid))]));const files={...savedFiles};const declaration_files=recipe.declaration_files||resources.filter(r=>['entity','mesh_definition'].includes(r.file_type)&&!r.generated).map(r=>r.original_path);const animations=recipe.animations||resources.filter(r=>r.file_type==='animation').map(r=>r.original_path);setConfig({...recipe,mode:recipe.mode&&recipe.mode!=='icon'?recipe.mode:'base',model_uid:model?.model_uid,base_appearance_uid:recipe.base_appearance_uid||model?.appearance_uid||'',files,animations,declaration_files,name:recipe.name||model?.name_en||'',author:recipe.author||model?.author||'',origin_mod:recipe.origin_mod||model?.origin_mod||'',notes:recipe.notes||model?.resource_notes||''});setSourceMode(recipe.source_mode|| (files.bundle?'directory':resources.length?'files':'directory'));setErrors({});setError('');},[]);
 const mode=String(config.mode||'base'),files:Record<string,string>=config.files||{};
 const update=(key:string,value:unknown)=>{setConfig(c=>({...c,[key]:value}));setErrors(e=>({...e,[key]:'',...(key==='declaration_files'?{declarations:''}:{})}));};
 const updateFile=(key:string,value:string)=>{setConfig(c=>({...c,files:{...c.files,[key]:value}}));setErrors(e=>({...e,[key]:'',textures:''}));};
 function validate(){const next:Record<string,string>={};const need=(key:string,valid:boolean)=>{if(!valid)next[key]='请填写必填项目';};if(['reuse','retexture','attachment'].includes(mode))need('base_appearance_uid',!!config.base_appearance_uid&&(mode!=='reuse'||config.base_appearance_uid!==model?.appearance_uid));if(['base','animated'].includes(mode)){if(sourceMode==='directory')need('bundle',!!files.bundle?.trim());else{need('mesh',!!files.mesh?.trim());need('declarations',!!config.declaration_files?.some((p:string)=>p.trim().toLowerCase().endsWith('.gfx')));}}if(mode==='animated'&&sourceMode==='files')need('animations',!!config.animations?.some((p:string)=>p.trim()));if(mode==='retexture'){need('material_slot',!!config.material_slot?.trim());need('textures',['diffuse','normal','specular'].some(k=>files[k]?.trim()));}if(mode==='attachment'){need('attachment',!!files.attachment?.trim());need('locator',!!config.locator?.trim());}setErrors(next);return Object.keys(next).length===0;}
 function payload(){const directory=sourceMode==='directory'&&['base','animated'].includes(mode),keys=directory?['bundle']:mode==='retexture'?['diffuse','normal','specular']:mode==='attachment'?['attachment']:mode==='reuse'?[]:['mesh','diffuse','normal','specular','preview'];const activeFiles=Object.fromEntries(keys.filter(key=>files[key]).map(key=>[key,files[key]]));const paths=mode==='reuse'?[]:directory?[files.bundle]:[...Object.values(activeFiles),...(['base','animated'].includes(mode)?(config.declaration_files||[]):[]),...(['base','animated'].includes(mode)?(config.animations||[]):[])].filter(Boolean);return {revision,paths,name:config.name,usage:mode==='attachment'?'attachment':'base',config:{...config,source_mode:directory?'directory':'files',files:activeFiles}};}
 const [draft,setDraft]=useState<Row>();
 const convert=['reuse','retexture','attachment'].includes(mode);
 const registration=['retexture','attachment'].includes(mode);
 useEffect(()=>{
   setDraft(undefined);setError('');
   if(mode==='reuse'&&config.base_appearance_uid)
     setDraft({kind:'physical',...payload()});
 },[config,sourceMode]);
 async function transfer(){
   if(!validate())return;
   setBusy(true);setError('');
   try{toScene(await bridge<Row>('scene_inspect',{revision,convert:payload().config}));}
   catch(e){setError(String(e));}finally{setBusy(false);}
 }
 async function submit(){if(!validate())return;setBusy(true);setError('');try{const result=await illustrated.run('physical_import',payload());onImported(result.snapshot,result.report);onClose();}catch(e){setError(String(e));}finally{setBusy(false);}}
 const file=(key:string,required=false,errorKey=key)=><PathField key={key} kind={['diffuse','normal','specular'].includes(key)?'texture':key==='mesh'?'mesh':undefined} label={t(fieldNames[key])} value={files[key]||''} onChange={value=>updateFile(key,value)} required={required} error={errors[errorKey]}/>;
 return <><DialogContent><fieldset disabled={busy} className="scene-layout">
   <div className="scene-left">
   <Field label={t("模型组合方式")}><div className="mode-segments" role="group" aria-label={t("模型组合方式")}>{Object.entries(modes).map(([key,label])=><button type="button" key={key} className={mode===key?'active':''} aria-pressed={mode===key} onClick={()=>{setConfig(c=>({...c,mode:key,base_appearance_uid:key==='reuse'&&c.mode!=='reuse'?'':c.base_appearance_uid}));setErrors({});}}>{t(label)}</button>)}</div></Field>
 {['reuse','retexture','attachment'].includes(mode)&&<Field label={marked('复用已有外观',true)} validationState={errors.base_appearance_uid?'error':undefined} validationMessage={errors.base_appearance_uid && localizeMessage(errors.base_appearance_uid)}><Select value={config.base_appearance_uid||''} onChange={e=>update('base_appearance_uid',e.target.value)}><option value="">{t("选择已有外观")}</option>{snapshot.state.appearances.filter(a=>a.recipe?.mode!=='icon'&&(a.appearance_uid!==model?.appearance_uid||mode!=='reuse')).map(a=><option key={a.appearance_uid} value={a.appearance_uid}>{a.name||a.appearance_uid}</option>)}</Select></Field>}
 {['base','animated'].includes(mode)&&<><Switch checked={sourceMode==='directory'} label={sourceMode==='directory'?t("完整 Mod / 资源目录"):t("逐项选择模型文件")} onChange={(_,d)=>{setSourceMode(d.checked?'directory':'files');setErrors({});}}/>{sourceMode==='directory'?<PathField label={t("完整 Mod / 资源目录")} directory required value={files.bundle||''} onChange={value=>updateFile('bundle',value)} error={errors.bundle}/>:<>{file('mesh',true)}<MultiFileField label={t("pdxmesh / Entity 声明 .gfx / .asset")} required paths={config.declaration_files||[]} onChange={paths=>update('declaration_files',paths)} error={errors.declarations}/>{file('diffuse')}{file('normal')}{file('specular')}<AnimationFiles paths={config.animations||[]} onChange={paths=>update('animations',paths)} required={mode==='animated'} error={errors.animations}/>{file('preview')}</>}</>}
 {mode==='retexture'&&<>{file('diffuse',false,'textures')}{file('normal',false,'textures')}{file('specular',false,'textures')}<Field label={marked('材质槽 / meshsettings 名称',true)} validationState={errors.material_slot?'error':undefined} validationMessage={errors.material_slot && localizeMessage(errors.material_slot)}><Input value={config.material_slot||''} onChange={(_,d)=>update('material_slot',d.value)}/></Field></>}
 {mode==='attachment'&&<>{file('attachment',true)}<Field label={marked('挂点 locator',true)} validationState={errors.locator?'error':undefined} validationMessage={errors.locator && localizeMessage(errors.locator)}><Input value={config.locator||''} onChange={(_,d)=>update('locator',d.value)}/></Field><Field label={marked('变换与动画继承备注')}><Textarea value={config.attachment_notes||''} onChange={(_,d)=>update('attachment_notes',d.value)}/></Field></>}
 {mode==='reuse'&&<Text size={200}>{t("完整复用已有外观，无需重新选择物理文件。")}</Text>}
 <details><summary>{uiText("来源与署名")}</summary><div className="asset-fields"><Field label={marked('资源组名称')}><Input value={config.name||''} onChange={(_,d)=>update('name',d.value)}/></Field><Field label={marked('模型作者')}><Input value={config.author||''} onChange={(_,d)=>update('author',d.value)}/></Field><Field label={marked('来源 Mod')}><Input value={config.origin_mod||''} onChange={(_,d)=>update('origin_mod',d.value)}/></Field><Field label={marked('资源来源备注')}><Textarea value={config.notes||''} onChange={(_,d)=>update('notes',d.value)}/></Field></div></details><FieldReference group="视觉资源"/><details><summary>{t("高级兼容信息（可选）")}</summary><div className="asset-fields"><Field label={marked('源 Entity 名称')}><Input value={config.source_entity||''} onChange={(_,d)=>update('source_entity',d.value)}/></Field><Field label={marked('源编号')}><Input value={config.legacy_source_id||''} onChange={(_,d)=>update('legacy_source_id',d.value)}/></Field><Field label={marked('源符号')}><Input value={config.legacy_source_stem||''} onChange={(_,d)=>update('legacy_source_stem',d.value)}/></Field></div></details><Text size={200}>{['retexture','attachment'].includes(mode)?t("如需导出，请转到自由组合，检查材质和挂点后保存。仅登记配置不会生成组合资源。"):t("目录模式自动收集物理文件；逐项模式需提供网格和 pdxmesh 声明，动画状态仍以原声明为准。")}</Text>{error&&<Text className="import-error">{localizeMessage(error)}</Text>}</div>
   <div className="scene-right"><div className="scene-row"><strong>{t('外观预览 · 静态姿态')}</strong>
     <Button size="small" onClick={()=>{if(validate()||(!convert&&files.mesh&&sourceMode==='files'))setDraft({kind:'physical',...payload()});}}>{t('预览外观')}</Button>
    </div>
    {active&&draft?<AssetPreview state={snapshot.state} model={model} draft={draft}/>:
     <div className="scene-placeholder">{t('选择来源后点「预览外观」。目录与声明将在临时目录中解析。')}</div>}
    {convert&&<><Button onClick={transfer}>{t('转到自由组合')}</Button>
     <small>{t('转换会替换组合页草稿。已有声明只提取主网格，需检查动画和挂件。外挂转换请选 .mesh。')}</small></>}</div>
  </fieldset></DialogContent><DialogActions><Button disabled={busy} onClick={onClose}>{t("取消")}</Button><Button appearance="primary" disabled={busy} onClick={submit}>{busy?<Spinner size="tiny"/>:registration?t("仅登记配置"):t("确认导入")}</Button></DialogActions></>;
}
