import LoadingRing from './LoadingRing';
import {t} from './i18n';
import FieldReference from './FieldReference';
import {useEffect,useState} from 'react';
import {Button,Field,Input,Textarea,Text} from '@fluentui/react-components';
import {useProjectBridge,type Row} from './api';
import FieldHelp from './FieldHelp';
import PathField from './PathField';
export default function RouteContractFields({row,onChange}:{row:Row;onChange:(patch:Row)=>void}){
 const bridge=useProjectBridge();
 const [actual,setActual]=useState<Row>(),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 const locked=!!(row.official_catalog_key||row.definition_verified),discoverable=!row.official_catalog_key&&['land','air'].includes(row.branch);
 useEffect(()=>{let live=true;setActual(undefined);setError('');bridge<Row>('route_inspect',{route:row}).then(r=>{if(live)setActual(r);}).catch(e=>{if(live)setError(String(e));});return()=>{live=false;};},[row.archetype,row.kind,row.probe_role,row.named_discovery]);
 async function discover(){setBusy(true);setError('');try{const result=await bridge<Row>('route_discover',{route:row});
  onChange({parent:result.parent,sprite:result.sprite,named_discovery:result.named_discovery,named_template:result.named_template,kind:result.kind,adapter:result.adapter,configuration_note:result.configuration_note});
 }catch(e){setError(String(e));}finally{setBusy(false);}}
 const report=row.named_discovery;
 return <><Text>{!actual&&!error&&<LoadingRing/>} {discoverable?t("可从游戏、已登记来源与本批批量导入的 Mod 读取装备族、父型号、sprite 和模块。"):locked?t("官方定义及已验证模板参数只读。"):t("自定义参数必须与适配器一致。")}</Text>{error&&<Text>{error}</Text>}{['parent','sprite','probe_role','adapter'].map(key=><Field key={key} label={<FieldHelp field={key}/>}><Input readOnly={key==='adapter'||locked&&!(discoverable&&['parent','sprite'].includes(key))} value={String((locked&&!discoverable?actual?.[key]??row[key]:row[key]??actual?.[key])??'')} placeholder={discoverable?t("留空从来源读取"):t("暂无已验证模板值")} onChange={(_,d)=>onChange({[key]:d.value})}/></Field>)}
 {discoverable&&<><PathField label={t("装备定义来源 Mod（可选）")} directory value={row.definition_root||''} onChange={definition_root=>onChange({definition_root})}/>
 <Field label={t("补充模块（每行一个 槽位 = 模块代码）")}><Textarea value={row.module_overrides||''} onChange={(_,d)=>onChange({module_overrides:d.value})}/></Field>
 <Button disabled={busy||!row.archetype} onClick={()=>void discover()}>{busy&&<LoadingRing/>}{busy?t("读取中…"):t("读取链路配置")}</Button>
 {report?.parent_candidates?.length>0&&<Text>{t("可选父型号")}{" "}{report.parent_candidates.join('、')}</Text>}
 {report?.sprite_candidates?.length>0&&<Text>{t("可选 sprite")}{" "}{report.sprite_candidates.join('、')}</Text>}
 {Object.entries<string[]>(report?.module_candidates||{}).map(([slot,options])=><Text key={slot}><strong>{slot}</strong> {options.join('、')||t("缺少兼容模块定义")}</Text>)}
 {report?.dependencies?.length>0&&<Text>{t("宿主 Mod")}{" "}{report.dependencies.join('、')}</Text>}</>}
 <Field label={<FieldHelp field="dependencies"/>}><Input value={row.dependencies||''} onChange={(_,d)=>onChange({dependencies:d.value})}/></Field>
<FieldReference group="装备与事件"/> <Text>{actual?.evidence}</Text>
 <details><summary>{t("模板实际装备参数与事件字段（只读）")}</summary><Field label={<FieldHelp field="module_slots"/>}><Textarea readOnly resize="vertical" value={actual?.equipment_template||'无已匹配装备模板'}/></Field><Field label={<FieldHelp field="modules"/>}><Textarea readOnly resize="vertical" value={actual?.event_template||'无已匹配事件模板'}/></Field></details>
 <details><summary>{t("自动生成字段说明")}</summary>{['visual_level','variant_name','derived_variant_name','technical_stem','technical_ident','type','model','allow_without_tech','obsolete','active','year','priority','is_buildable','is_convertable','can_be_produced'].map(key=><p key={key}><FieldHelp field={key}/></p>)}</details></>;
}
