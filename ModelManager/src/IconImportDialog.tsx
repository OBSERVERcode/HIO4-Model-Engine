import type {ImportPane} from './ModelImportDialog';
import {TextureImage} from './ImportTextures';
import GameLibrary from './GameLibrary';
import {localizeMessage, t} from './i18n';
import FieldReference from './FieldReference';
import FieldHelp from './FieldHelp';
import {useEffect,useState} from 'react';
import {Button,Checkbox,DialogContent,DialogActions,Field,Input,Text,Spinner} from '@fluentui/react-components';
import PathField from './PathField';
import {useProjectBridge,type Row,type Snapshot} from './api';

const required=(label:string)=><span>{label} <span className="field-required">{t("必填")}</span></span>;
export default function IconPanel({active,busy,setBusy,onClose,revision,onImported,snapshot,model}:ImportPane){
 const bridge=useProjectBridge();
 const[config,setConfig]=useState<Row>({files:{}}),[errors,setErrors]=useState<Record<string,string>>({}),[error,setError]=useState('');
 useEffect(()=>{const family=snapshot.state.families.find(f=>f.family_uid===model?.family_uid);const previous=snapshot.state.icons.find(i=>i.model_uid===model?.model_uid)||snapshot.state.icons.find(i=>!i.model_uid&&i.family_uid===family?.family_uid);const resource=snapshot.state.resources.find(r=>r.resource_uid===previous?.resource_uid);setConfig({mode:'icon',model_uid:model?.model_uid,icon_uid:previous?.icon_uid,files:{icon:resource?.original_path||''},name:model?.name_en||'',game_tag:previous?.game_tag||model?.game_tag||'',archetype:previous?.archetype||model?.archetype||'',first_service_year:family?.first_service_year||previous?.first_service_year||'',add_to_pool:previous?.add_to_pool??true,default_for_chassis:previous?.default_for_chassis??false,prefer_pool_icon:previous?.prefer_pool_icon,technology_icon:previous?.technology_icon??false,derived_icon:previous?.derived_icon??previous?.default_for_chassis??false});setErrors({});setError('');},[]);
 const update=(key:string,value:unknown)=>{setConfig(c=>({...c,[key]:value}));setErrors(e=>({...e,[key]:''}));};
 function validate(){const next:Record<string,string>={};if(!config.files?.icon?.trim())next.icon='请选择 DDS 图标文件';else if(!config.files.icon.toLowerCase().endsWith('.dds'))next.icon='装备设计器图标必须是 DDS';if(!config.game_tag?.trim())next.game_tag='请填写目标国家';if(!config.archetype?.trim())next.archetype='请填写装备族键';if(!/^[0-9]{1,4}$/.test(String(config.first_service_year||'')))next.first_service_year='请先填写基础型号的首次服役年';setErrors(next);return !Object.keys(next).length;}
 async function submit(){if(!validate())return;setBusy(true);setError('');try{const result=await bridge<{snapshot:Snapshot;report:Row}>('physical_import',{revision,paths:[config.files.icon],name:config.name,usage:'icon',config});onImported(result.snapshot,result.report);onClose();}catch(e){setError(String(e));}finally{setBusy(false);}}
 return <><DialogContent><fieldset disabled={busy} className="scene-layout">
   <div className="scene-left">
   <GameLibrary icon root={snapshot.state.project.game_root||''} disabled={busy} onPick={item=>{update('files',{icon:item.path});setErrors({});}}/><PathField kind="dds" label={t("DDS 图标")} required value={config.files?.icon||''} onChange={value=>{setConfig(c=>({...c,files:{...c.files,icon:value}}));setErrors(e=>({...e,icon:''}));}} error={errors.icon}/><Field label={<><FieldHelp field="game_tag"/><span className="field-required">{t("必填")}</span></>} validationState={errors.game_tag?'error':undefined} validationMessage={errors.game_tag && localizeMessage(errors.game_tag)}><Input value={config.game_tag||''} onChange={(_,d)=>update('game_tag',d.value.toUpperCase())} placeholder="USA"/></Field><Field label={<><FieldHelp field="archetype"/><span className="field-required">{t("必填")}</span></>} validationState={errors.archetype?'error':undefined} validationMessage={errors.archetype && localizeMessage(errors.archetype)}><Input value={config.archetype||''} onChange={(_,d)=>update('archetype',d.value)} placeholder="modern_tank_chassis"/></Field><Field label={<><FieldHelp field="first_service_year"/><span className="field-required">{t("必填")}</span></>} validationState={errors.first_service_year?'error':undefined} validationMessage={errors.first_service_year && localizeMessage(errors.first_service_year)}><Input type="number" readOnly={!!model} value={String(config.first_service_year||'')} onChange={(_,d)=>update('first_service_year',d.value)} placeholder={t("先保存基础型号年份")}/></Field><Checkbox label={t("加入可选池")} checked={!!config.add_to_pool} onChange={(_,data)=>update('add_to_pool',data.checked===true)}/>
 {config.add_to_pool&&<Checkbox label={t('设计器优先显示（1，普通为 0.001）')} checked={config.prefer_pool_icon??!!config.default_for_chassis} onChange={(_,data)=>update('prefer_pool_icon',data.checked===true)}/>}
 <Checkbox label={t("科技树图标")} checked={!!config.technology_icon} onChange={(_,data)=>update('technology_icon',data.checked===true)}/>
 <Checkbox label={t("派生设计图标（需要唯一派生键）")} checked={!!config.derived_icon} onChange={(_,data)=>update('derived_icon',data.checked===true)}/>
 <Checkbox label={t("设为生产默认图标")} checked={!!config.default_for_chassis} onChange={(_,data)=>update('default_for_chassis',data.checked===true)}/>
 <Text size={200}>{t("构建时按当前宿主和服役年份查找具体底盘。关联型号时使用其基础家族的服役年份。")}</Text><FieldReference group="图标与项目"/>{error&&<Text className="import-error">{localizeMessage(error)}</Text>}</div>
   <div className="scene-right"><strong>{t('图标预览')}</strong>
    {active&&<TextureImage path={config.files?.icon||''} label={t('装备图标')}/>}
    <small>{t('透明区域以棋盘格显示。此页只保存图标与用途，不更改模型贴图。')}</small></div>
  </fieldset></DialogContent><DialogActions><Button disabled={busy} onClick={onClose}>{t("取消")}</Button><Button appearance="primary" disabled={busy} onClick={submit}>{busy?<Spinner size="tiny"/>:t("确认导入")}</Button></DialogActions></>;
}
