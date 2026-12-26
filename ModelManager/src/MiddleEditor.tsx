import LoadingRing from './LoadingRing';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {t} from './i18n';
import {useState} from 'react';
import {Button,Field,Input,Slider} from '@fluentui/react-components';
import {clone,type Row,type State} from './api';
import {withIntervals,capacityUsed} from './Numbering';
import {useNoticeState} from './Notices';
import DeleteScope from './DeleteScope';
import LevelLabel from './LevelLabel';
export default function MiddleEditor({state,major,mid,mode,onSave,onClose}:{state:State;major:string;mid:Row;mode:'game'|'reality';onSave:(s:State)=>Promise<void>;onClose:()=>void}){
 const [name,setName]=useState(mid.name),[code,setCode]=useState(mid.code),[busy,setBusy]=useState(false),[,error]=useNoticeState('error');
 const rows=withIntervals(state,major,[mid.key]);const current=rows.find(r=>r.key===mid.key)!;
 const used=capacityUsed(state,major,mid.key),max=100-rows.filter(r=>r.key!==mid.key).reduce((n,r)=>n+r.capacity,0);
 const [capacity,setCapacity]=useState(current.capacity);
 async function save(){setBusy(true);try{if(!name.trim()||!code.trim())throw Error('请填写缩写和名称');if(!Number.isInteger(capacity)||capacity<used||capacity>max)throw Error(t('家族上限必须为 {0}–{1} 的整数',used,max));const next=clone(state),field=mode==='game'?'classification_catalog':'reality_classification_catalog';let parent=(next.project[field]||=[]).find((c:Row)=>c.code===major);if(!parent){parent={code:major,children:[]};next.project[field].push(parent);}const existing=parent.children.find((r:Row)=>r.key===mid.key);if(existing)Object.assign(existing,{name:name.trim(),code:code.trim()});else parent.children.push({...mid,name:name.trim(),code:code.trim()});if(mode==='game'){current.capacity=capacity;(next.project.numbering_plan||={})[major]=rows;}await onSave(next);onClose();}catch(e){error(String(e));}finally{setBusy(false);}}
 const start=rows.slice(0,rows.findIndex(r=>r.key===mid.key)).reduce((n,r)=>n+r.capacity*10,0);
 return <div className="editor-shell is-open country-editor"><SidebarResize editor/><aside className="editor"><div className="editor-head"><strong><LevelLabel name={t("编辑装备系列")} level="II"/></strong><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={t("关闭系列编辑")} onClick={onClose}/></div><div className="editor-scroll asset-fields"><Field label={t("缩写")}><Input value={code} onChange={(_,d)=>setCode(d.value.toUpperCase())}/></Field><Field label={t("名称")}><Input value={name} onChange={(_,d)=>setName(d.value)}/></Field>{mode==='game'&&<><Field label={t("家族上限（每个国家：已占 {0}，可分配至 {1}）", used, max)}><Slider min={0} max={100} step={1} value={capacity} onChange={(_,d)=>setCapacity(Math.max(used,Math.min(max,d.value)))}/><Input type="number" min={used} max={max} step={1} value={String(capacity)} onChange={(_,d)=>setCapacity(Number(d.value))}/></Field><p>{t("每个家族 10 个号位；本系列相对区间")}{" "}{capacity?`${start}–${start+capacity*10-1}`:t("未分配")}{t("。保存后重新计算展示编号，永久技术标识不变。")}</p></>}</div><div className="editor-foot"><DeleteScope state={state} scope={{kind:'middle',id:mid.key,major,mode}} onSave={async next=>{await onSave(next);onClose();}}/><Button disabled={busy} onClick={onClose}>{t("取消")}</Button><Button appearance="primary" disabled={busy} onClick={save}>{busy&&<LoadingRing/>}{t("保存")}</Button></div></aside></div>;
}
