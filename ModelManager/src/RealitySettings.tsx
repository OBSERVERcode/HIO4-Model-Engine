import LoadingRing from './LoadingRing';
import {t as uiText} from './i18n';
import {usePanelHistory} from './ProjectHistory';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {useProjectId} from './api';
import {gameReferences} from './hostCatalog';
import {t} from './i18n';
import MiddleEditor from './MiddleEditor';
import DeleteScope from './DeleteScope';
import {useNoticeState} from './Notices';
import PositionClassFields from './PositionClassFields';
import {hostId} from './hostCatalog';
import {gamePositions,gamePositionName} from './gamePositions';
import PositionHeader from './PositionHeader';
import PositionTree from './PositionTree';
import {positionCatalogue} from './positionCatalog';
import LockStatus from './LockStatus';
import {useEffect,useState} from 'react';
import {createPortal} from 'react-dom';
import {Button,Text} from '@fluentui/react-components';
import Select from './SearchSelect';
import {realityRoleLabel, realityRolesFor} from './realityRoles';
import {clone,type State,type Row} from './api';
export default function RealitySettings({hostControls,state,onSave,filter,onCreate,creating,onOpen}:{hostControls?:React.ReactNode;state:State;onSave:(s:State)=>Promise<void>;filter:string;onCreate:()=>void;creating:boolean;onOpen:()=>void}){
 const projectId=useProjectId();
 const [editingMiddle,setEditingMiddle]=useState<{major:string;mid:Row}|null>(null);
 async function reorder(major:string,keys:string[]){try{const next=clone(state);(next.project.reality_middle_order||={})[major]=keys;await onSave(next);}catch(e){setError(String(e));}}
 const[draft,setDraft]=useState<Row|null>(null);
 const catalog:Row[]=realityRolesFor(state);
 const[id,setId]=useState<string|null>(null),[links,setLinks]=useState<string[]>([]),[changed,setChanged]=useState(false),[error,setError]=useNoticeState('error'),[busy,setBusy]=useState(false),[search,setSearch]=useState('');
 useEffect(()=>{setId(null);setEditingMiddle(null);setChanged(false);setError('');},[filter,projectId,hostId(state.project)]);
 useEffect(()=>{if(creating){setId(null);setEditingMiddle(null);}},[creating]);
 const panelEdited=usePanelHistory(id&&draft?'reality/'+hostId(state.project)+'/'+id:null,{draft,links,changed},v=>{setDraft(v.draft);setLinks(v.links);setChanged(v.changed)},busy);
 const active=catalog.find(r=>r.id===id),reference=id?gameReferences[id]:undefined;
 const exact=reference?.mapping_status==='exact'&&!reference?.default;
 const targets=gamePositions(state);
 const savedLinks:string[]|undefined=id?state.project.role_links?.[hostId(state.project)]?.[id]:undefined;
 const existing=savedLinks?.slice(0,1)??targets.filter(r=>r.reality_roles.includes(id)).map(r=>r.route_uid);
 const current=changed?links:existing;
 async function save(){if(busy||!id||!draft)return;if(!draft.major||!draft.group||!draft.name?.trim()||!draft.code?.trim()){setError(uiText("请选择所属装备类别、装备系列并填写具体定位缩写与名称"));return;}setBusy(true);try{const next=clone(state);
  const fields:Row={major:draft.major,group:draft.group,subrange:draft.subrange,branch:draft.branch,code:draft.code.trim(),name:draft.name.trim()};
  // Changing only a chassis link must leave the catalog and its digest intact.
  if(Object.keys(fields).some(k=>fields[k]!==active?.[k])){
   (next.project.reality_position_overrides ||= {})[id]={...next.project.reality_position_overrides?.[id],...fields};
  }
  if(changed){
   if(current.some(v=>!targets.some(t=>t.route_uid===v))||current.length>1)throw Error(t('请选择有效且不重复的游戏定位'));
   const profiles=next.project.role_links||={};
   (profiles[hostId(next.project)]||={})[id]=current;
  }await onSave(next);setChanged(false);}catch(e){setError(String(e));}finally{setBusy(false);}}
 const rows=catalog.map(r=>({id:r.id,major:r.major||'CUSTOM',middle:r.group||'自定义',label:`${r.code||r.id.toUpperCase()} ${realityRoleLabel(r)}`,searchText:[r.name,r.en,...targets.filter(p=>p.reality_roles.includes(r.id)).map(g=>g.code+' '+g.name+' '+g.archetype)].join(' '),locked:false,description:state.project.role_links?.[hostId(state.project)]?.[r.id]?t('自定义映射'):r.mapping_status==='exact'?t('内置映射'):r.official_key?t("近似映射"):t("自定义映射")}));
 const host=document.getElementById('position-editor-host-'+projectId);
 return <><PositionHeader host={hostControls} title={t("现实定位")} description={t("点击条目，在右侧查看或编辑游戏定位映射。")} search={search} onSearch={setSearch} onAdd={()=>{setId(null);onCreate();}}><PositionTree onReorder={reorder} onEditMiddle={(major,mid)=>{onOpen();setId(null);setEditingMiddle({major,mid});}} categories={positionCatalogue(state,'reality')} rows={rows} filter={filter} search={search} selected={id} onSelect={r=>{onOpen();setEditingMiddle(null);setId(r.id);setDraft(clone(catalog.find(x=>x.id===r.id)!));setChanged(false);setError('');}}/></PositionHeader>
 {host&&editingMiddle&&!creating&&createPortal(<MiddleEditor key={editingMiddle.major+editingMiddle.mid.key} state={state} mode="reality" major={editingMiddle.major} mid={editingMiddle.mid} onSave={onSave} onClose={()=>setEditingMiddle(null)}/>,host)}
 {host&&active&&!creating&&createPortal(<div className="editor-shell is-open"><SidebarResize editor/><aside className="editor"><div className="editor-head"><strong>{active.code||active.id.toUpperCase()} {realityRoleLabel(active)}</strong><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={t("关闭现实定位编辑")} onClick={()=>setId(null)}/></div><div className="editor-scroll asset-fields">
 {draft&&<PositionClassFields state={state} mode="reality" row={draft} onChange={setDraft}/>}
 {id&&(changed||state.project.role_links?.[hostId(state.project)]?.[id])&&<Button disabled={busy} onClick={async()=>{const next=clone(state);const overrides=next.project.role_links?.[hostId(next.project)];if(overrides)delete overrides[id];setBusy(true);try{if(state.project.role_links?.[hostId(state.project)]?.[id])await onSave(next);setChanged(false);}catch(e){setError(String(e));}finally{setBusy(false);}}}>{t('恢复内置映射')}</Button>}
 <strong>{t('当前宿主的游戏定位')} · {current.filter(Boolean).length}</strong>
 <small>{t('每个现实定位只能对应一个游戏定位')}</small>
 {reference?.official_key&&!reference.default&&<div className="mapping-evidence"><strong className="mapping-lock">{exact?t('内置映射'):t("近似映射")}</strong><p>{t('原始参考')} · {reference.official_key}</p><p>{reference.note}</p><small>{t("依据：")}{reference.evidence}</small></div>}
 {current.map((routeId,index)=><div className="path-input-row" key={index}><Select disabled={busy} value={routeId} onChange={e=>{const next=[...current];next[index]=e.target.value;setLinks(next);setChanged(true);}}><option value="">{t("搜索并选择游戏定位")}</option>{targets.map(r=><option key={r.route_uid} value={r.route_uid}>{r.code||r.archetype||t("待设置")} {gamePositionName(r)}</option>)}</Select><Button disabled={busy} onClick={()=>{setLinks(current.filter((_,i)=>i!==index));setChanged(true);}}>{t("移除")}</Button></div>)}<Button disabled={busy||current.length>0} onClick={()=>{setLinks(['']);setChanged(true);}}>{t("＋ 添加游戏定位")}</Button>
 </div><div className="editor-foot"><DeleteScope state={state} scope={{kind:'reality',id}} onSave={async next=>{await onSave(next);setId(null);}}/><Button onClick={()=>setId(null)}>{t("取消")}</Button><Button appearance="primary" disabled={busy} data-panel-save data-panel-edited={panelEdited} onClick={save}>{busy&&<LoadingRing/>}{busy?t("保存中…"):t("保存")}</Button></div></aside></div>,host)}</>;
}
