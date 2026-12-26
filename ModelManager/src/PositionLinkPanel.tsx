import LoadingRing from './LoadingRing';
import {t as uiText} from './i18n';
import {usePanelHistory} from './ProjectHistory';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {HostBadge} from './HostBadge';
import {availableOnHost,hostBadge} from './hostCatalog';
import {realityRoleLabel,realityRolesFor} from './realityRoles';
import {PositionSummary,TechnologyLinks} from './TechnologyLinks';
import {t} from './i18n';
import FieldHelp from './FieldHelp';
import RouteContractFields from './RouteContractFields';
import DeleteScope from './DeleteScope';
import {useNoticeState} from './Notices';
import PositionClassFields from './PositionClassFields';
import {useState} from 'react';
import {gamePositionName, gamePositions} from './gamePositions';
import {Button,Field,Input,Text} from '@fluentui/react-components';
import Select from './SearchSelect';
import LockStatus from './LockStatus';
import {useProjectBridge,clone,type Row,type State} from './api';
export default function PositionLinkPanel({state,initial,onSave,onClose,defaults}:{state:State;defaults?:Record<string,Row>;initial?:Row;onSave:(s:State)=>Promise<void>;onClose:()=>void}){
 const bridge=useProjectBridge();
 const defs=gamePositions(state);
 const positions:Row[]=[...defs,...state.routes.filter(r=>availableOnHost(state.project,r)&&!defs.some(d=>d.route_uid===r.route_uid)&&!r.official_catalog_key&&!r.definition_verified&&r.adapter!=='ui_fixture_only'&&r.code).map(r=>({...r,name:r.name+'（待代码核实）'}))],title=initial&&(initial.official_catalog_key||initial.definition_verified||initial.utt)?t('链路详情'):initial?t('编辑链路'):t('新增链路');
 const[id,setId]=useState(initial?.route_uid||''),[draft,setDraft]=useState<Row>(()=>clone(state.routes.find(r=>r.route_uid===initial?.route_uid)||{})),[error,setError]=useNoticeState('error'),[busy,setBusy]=useState(false);
 usePanelHistory('link/'+(initial?.route_uid||'new'),{id,draft},v=>{setId(v.id);setDraft(v.draft)},busy);
 function select(value:string){setId(value);setError('');setDraft(clone(state.routes.find(r=>r.route_uid===value)||{}));}
 const target=defs.find(d=>d.route_uid===id);
 const readonly=!!(target?.utt||target?.official_catalog_key||target?.definition_verified);
 const mapped=realityRolesFor(state).filter(r=>target?.reality_roles?.includes(r.id));
 async function save(){if(readonly||!id||busy)return;if(!draft.major_class||!draft.subrange||!draft.name?.trim()||!draft.code?.trim()){setError(uiText("请选择所属装备类别、装备系列并填写具体定位缩写与名称"));return;}setBusy(true);try{
 const next=clone(state),resolved=await bridge<Row>('route_resolve',{route:draft,revision:state.project.revision});
 if((draft.official_catalog_key||draft.definition_verified)&&resolved.archetype!==draft.archetype)throw Error('所选模板会改变官方定位，请选择兼容链路');
 next.routes[next.routes.findIndex(r=>r.route_uid===id)]={...draft,...resolved};
 // One equipment family can have several legacy reality mappings; share link settings.
 if(draft.official_catalog_key)for(const route of next.routes){
  if(route.route_uid!==id&&route.official_catalog_key&&route.archetype===draft.archetype)
   for(const key of ['major_class','subrange','branch','code','kind','adapter','sprite','probe_role','icon_gfx','weight','configuration_status','configuration_note'])
    if(key in resolved)route[key]=resolved[key];
 }
 await onSave(next);onClose();
 }catch(e){setError(String(e));}finally{setBusy(false);}}
 return <div className="editor-shell is-open"><SidebarResize editor/><aside className="editor"><div className="editor-head"><strong>{title}</strong><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={t("关闭")+title} onClick={onClose}/></div><div className="editor-scroll asset-fields">
 {(!initial||!readonly)&&<Field label={<span className="link-position-label">{t("所属游戏定位")}{target&&<HostBadge label={hostBadge(state.project,target)}/>}{(draft.official_catalog_key||draft.definition_verified)&&<LockStatus label={t("官方定位已锁定")}/>}</span>}><Select disabled={!!initial} value={id} onChange={e=>select(e.target.value)}><option value="">{t("搜索并选择定位")}</option>{positions.map(r=><option key={r.route_uid} value={r.route_uid}>{r.code||r.archetype} {gamePositionName(r)}</option>)}</Select></Field>}
 {target&&readonly&&<PositionSummary state={state} row={target}/>}
 {target&&<div className="mapped-position-list"><strong>{t('对应现实定位')} · {mapped.length}</strong>
 {mapped.map(r=><Text key={r.id} size={200}>{r.code} · {realityRoleLabel(r)}</Text>)}</div>}
 {readonly&&target?<TechnologyLinks defaults={defaults} row={target} state={state}/>:id&&<><PositionClassFields state={state} mode="game" row={draft} onChange={setDraft} lockedName={!!(draft.official_catalog_key||draft.definition_verified)}/><Field label={<span className="link-position-label"><FieldHelp field="archetype"/>{(draft.official_catalog_key||draft.definition_verified)&&<LockStatus label={t("游戏代码已核实")}/>}</span>}><Input readOnly={!!(draft.official_catalog_key||draft.definition_verified)} value={draft.archetype||''} onChange={(_,d)=>setDraft({...draft,archetype:d.value})}/></Field>
 {<Field label={<FieldHelp field="icon_gfx"/>}><Input value={draft.icon_gfx||''} onChange={(_,d)=>setDraft({...draft,icon_gfx:d.value})}/></Field>}
 <RouteContractFields row={draft} onChange={patch=>setDraft({...draft,...patch})}/>
 <Text size={200}>{t("按科技档位导出插件配置。按装备族导入，不选择单项科技型号。适配器、角色和 sprite 由已验证模板匹配；模型文件与接收国家在单位中设置。")}</Text>
 {draft.configuration_status==='needs_adapter'&&<Text size={200}>{t("此定位尚无已验证模板，保存后仍需适配。")}</Text>}</>}
 </div><div className="editor-foot">{!readonly&&initial&&<DeleteScope state={state} scope={{kind:'route',id}} onSave={async next=>{await onSave(next);onClose();}}/>}<Button disabled={busy} onClick={onClose}>{readonly?t("关闭"):t("取消")}</Button>{!readonly&&<Button appearance="primary" disabled={!id||busy} data-panel-save data-panel-edited={JSON.stringify(draft)!==JSON.stringify(state.routes.find(r=>r.route_uid===id)||{})} onClick={save}>{busy&&<LoadingRing/>}{busy?t("保存中…"):t("保存")}</Button>}</div></aside></div>;
}
