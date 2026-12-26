import LoadingRing from './LoadingRing';
import {usePanelHistory} from './ProjectHistory';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {t} from './i18n';
import LevelLabel from './LevelLabel';
import {useNoticeState} from './Notices';
import {branchOrder,branchLabel} from './classificationOrder';
import {useState} from 'react';
import {Button,Field,Input,Text} from '@fluentui/react-components';
import Select from './SearchSelect';
import {positionCatalogue,addPositionCategory,newRealityPosition,type PositionMode} from './positionCatalog';
import {bridge,clone,uid,type State,type Row} from './api';
export default function PositionCreatePanel({state,mode,filter,onSave,onClose,majorOnly=false}:{majorOnly?:boolean;state:State;mode:PositionMode;filter:string;onSave:(s:State)=>Promise<void>;onClose:()=>void}){
 const categories=positionCatalogue(state,mode,true),branch=filter==='all'?'land':filter.split('/')[0],first=categories.find(c=>c.code===filter.split('/')[1])||categories.find(c=>c.branch===branch);
 const[draft,setDraft]=useState<Row>({level:majorOnly?'major':'middle',branch,major:first?.code||'',middle:first?.children[0]?.key||'',code:'',name:'',kind:branch==='sea'?'direct_pool':'auxiliary',archetype:'',parent:'',icon_gfx:''});
 const [initialDraft]=useState(draft);
 const[links,setLinks]=useState<string[]>([]),[busy,setBusy]=useState(false),[error,setError]=useNoticeState('error');
 usePanelHistory('position/'+mode,{draft,links},v=>{setDraft(v.draft);setLinks(v.links)},busy);
 const parent=categories.find(c=>c.code===draft.major&&c.branch===draft.branch);
 const update=(key:string,value:string)=>{setDraft(d=>({...d,[key]:value}));setError('');};
 async function save(){setBusy(true);setError('');try{let next:State;
 if(majorOnly)next=addPositionCategory(state,'game',{...draft,level:'major'});
 else if(draft.level==='middle')next=addPositionCategory(state,mode,draft);
 else if(mode==='reality')next=newRealityPosition(state,draft,[]);
 else{if(!parent?.children.some((m:Row)=>m.key===draft.middle))throw Error('请选择所属装备类别和装备系列');if(!/^[A-Z][A-Z0-9_]*$/.test(draft.code)||!draft.name.trim())throw Error('请填写缩写和全名');if(state.routes.some(r=>r.major_class===draft.major&&r.subrange===draft.middle&&r.code===draft.code))throw Error('该装备系列中已存在相同缩写');next=clone(state);next.routes.push({route_uid:uid(),code:draft.code,name:draft.name.trim(),major_class:draft.major,subrange:draft.middle,branch:draft.branch,kind:'direct_pool',adapter:'pending_official',configuration_status:'needs_link',configuration_note:'请通过新增链路核实装备族键；导入方式在导出设置中统一选择'});}
 await onSave(next);onClose();}catch(e){setError(String(e));}finally{setBusy(false);}}
 return <div className="editor-shell is-open"><SidebarResize editor/><aside className="editor"><div className="editor-head"><strong>{majorOnly?t("新增装备类别"):t("新增定位")}</strong><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={majorOnly?t("关闭新增装备类别"):t("关闭新增定位")} disabled={busy} onClick={onClose}/></div><div className="editor-scroll asset-fields">{!majorOnly&&<Field label={t("新增级别")}><Select value={draft.level} onChange={e=>update('level',e.target.value)}><option value="middle">{t("装备系列")}</option><option value="leaf">{t("具体定位")}</option></Select></Field>}<Field label={t("军种")}><Select value={draft.branch} onChange={e=>{const branch=e.target.value,c=categories.find(c=>c.branch===branch);setDraft({...draft,branch,major:c?.code||'',middle:c?.children[0]?.key||'',kind:branch==='sea'?'direct_pool':draft.kind});}}>{branchOrder(state.project).map(k=><option key={k} value={k}>{t(branchLabel(k,state.project))}</option>)}</Select></Field>
 {!majorOnly&&<Field label={<LevelLabel name={t("所属装备类别")} level="I"/>}><Select value={draft.major} onChange={e=>{const major=e.target.value,c=categories.find(c=>c.code===major);setDraft({...draft,major,middle:c?.children[0]?.key||''});}}><option value="">{t("选择装备类别")}</option>{categories.filter(c=>c.branch===draft.branch).map(c=><option key={c.code} value={c.code}>{c.code} {t(c.name)}</option>)}</Select></Field>}
 {draft.level==='leaf'&&<Field label={<LevelLabel name={t("所属装备系列")} level="II"/>}><Select value={draft.middle} onChange={e=>update('middle',e.target.value)}><option value="">{t("选择装备系列")}</option>{parent?.children.map((m:Row)=><option key={m.key} value={m.key}>{m.code} {t(m.name)}</option>)}</Select></Field>}
 <Field label={t("缩写")}><Input value={draft.code} onChange={(_,d)=>update('code',d.value.toUpperCase())}/></Field><Field label={t("全名")}><Input value={draft.name} onChange={(_,d)=>update('name',d.value)}/></Field>

 </div><div className="editor-foot"><Button disabled={busy} onClick={onClose}>{t("取消")}</Button><Button appearance="primary" disabled={busy} data-panel-save data-panel-edited={links.length>0||JSON.stringify(initialDraft)!==JSON.stringify(draft)} onClick={save}>{busy&&<LoadingRing/>}{busy?t("保存中…"):t("保存")}</Button></div></aside></div>;
}
