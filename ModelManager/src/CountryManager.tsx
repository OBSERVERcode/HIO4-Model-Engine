import LoadingRing from './LoadingRing';
import {usePanelHistory} from './ProjectHistory';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {useProjectId} from './api';
import {t} from './i18n';
import ListPanel from './ListPanel';
import {createPortal} from 'react-dom';
import {useNoticeState} from './Notices';
import {useState} from 'react';
import {Button,Field,Input,Text} from '@fluentui/react-components';
import {Add20Regular} from '@fluentui/react-icons';

import LockStatus from './LockStatus';
import {CountryIdentity} from './CountryLanguage';
import names from './countryNames.json';
import {countryInfo,displayCountryTags} from './countries';
import {clone,uid,type Row,type State} from './api';
export function activateCountry(state:State,tag:string){
 if(state.countries.some(c=>c.source_tag===tag))return;
 const start=Math.max(0,...state.countries.map(c=>Number(c.range_end)||0));
 const low=(Math.floor(start/1000)+1)*1000;
 state.countries.push({country_uid:uid(),source_tag:tag,game_tag:tag,range_start:low,range_end:low+999});
 state.countries.sort((a,b)=>a.source_tag.localeCompare(b.source_tag));
}
export default function CountryManager({state,onSave}:{state:State;onSave:(s:State)=>Promise<void>}){
 const projectId=useProjectId();

 const [search,setSearch]=useState(''),[draft,setDraft]=useState<Row|null>(null),[busy,setBusy]=useState(false),[error,setError]=useNoticeState('error');
 const editorHost=document.getElementById('ordering-editor-host-'+projectId);
 const panelEdited=usePanelHistory(draft?'country/'+(draft.original_tag||'new'):null,draft,setDraft,busy);
 const custom:Row[]=state.project.custom_countries||[];
 const rows=[...displayCountryTags.filter(tag=>!custom.some(c=>c.tag===tag)).map<Row>(tag=>({tag,...countryInfo(tag),official:true})),...custom.map<Row>(c=>({...c,official:false}))].sort((a,b)=>a.tag.localeCompare(b.tag));
 function edit(row?:Row){setError('');setDraft(row?{...row,short_zh:row.short_zh||row.zh,short_en:row.short_en||row.en,original_tag:row.tag}:{tag:'',zh:'',en:'',image:'',source_mod:''});}
 async function flag(file?:File){if(!file||!draft)return;setError('');try{
  if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>2*1024*1024)throw Error('请选择不超过 2 MB 的 PNG、JPEG 或 WebP 国旗');
  const data=await new Promise<string>((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(String(reader.result));reader.onerror=reject;reader.readAsDataURL(file);});
  const img=await new Promise<HTMLImageElement>((resolve,reject)=>{const item=new Image();item.onload=()=>resolve(item);item.onerror=reject;item.src=data;});
  if(img.naturalWidth<82||img.naturalHeight<52)throw Error('国旗至少需要 82×52 像素，以保持与原版相同的清晰度');
  setDraft({...draft,image:data});
 }catch(e){setError(String(e));}}
 async function save(){if(!draft)return;setBusy(true);setError('');try{
  const next=clone(state),tag=draft.tag.trim().toUpperCase();
  if(!draft.official){
   if(!/^[A-Z][A-Z0-9]{2}$/.test(tag)||/^D\d{2}$/.test(tag))throw Error('TAG 必须为三个大写字母／数字且以字母开头；D00–D99 为动态国家保留');
   if(tag in names||(displayCountryTags.includes(tag)&&tag!==draft.original_tag)||custom.some(c=>c.tag===tag&&c.tag!==draft.original_tag)||state.countries.some(c=>c.source_tag===tag&&c.source_tag!==draft.original_tag))throw Error('该 TAG 已存在，不能覆盖原版或其他国家');
   if(!draft.short_zh?.trim()||!draft.short_en?.trim()||!draft.zh.trim()||!draft.en.trim()||!draft.image||!draft.source_mod?.trim())throw Error('请填写中英文全称和简称、来源 Mod 并选择清晰国旗');
   next.project.custom_countries=[...custom.filter(c=>c.tag!==draft.original_tag),{tag,zh:draft.zh.trim(),en:draft.en.trim(),short_zh:draft.short_zh.trim(),short_en:draft.short_en.trim(),image:draft.image,source_mod:draft.source_mod.trim()}].sort((a,b)=>a.tag.localeCompare(b.tag));
   if(draft.original_tag&&tag!==draft.original_tag){
    next.countries.forEach(c=>{if(c.source_tag===draft.original_tag)c.source_tag=tag;if(c.game_tag===draft.original_tag)c.game_tag=tag;});
    next.deployments.forEach(d=>{if(d.game_tag===draft.original_tag)d.game_tag=tag;});
    next.icons.forEach(i=>{if(i.game_tag===draft.original_tag)i.game_tag=tag;});
   }
  }
  activateCountry(next,tag);await onSave(next);setDraft(null);
 }catch(e){setError(String(e));}finally{setBusy(false);}}
 return <><div className="pagehead"><div><Text size={700} weight="semibold">{t("国家管理")}</Text><p>{t("按 TAG 排序。原版国家只读；新增项登记其他 Mod 已定义的国家，不生成新国家定义。")}</p></div><Button icon={<Add20Regular/>} onClick={()=>edit()}>{t("新增国家")}</Button></div><ListPanel header={<Input className="position-search" aria-label={t("查找国家")} placeholder={t("查找 TAG、中文或英文名称")} value={search} onChange={(_,d)=>setSearch(d.value)}/>}><div className="country-catalog">{rows.filter(r=>`${r.tag} ${r.zh} ${r.en} ${r.short_zh||''} ${r.short_en||''}`.toLowerCase().includes(search.toLowerCase())).map(r=><button className="country-catalog-row" key={r.tag} onClick={()=>edit(r)}><CountryIdentity tag={r.tag} project={state.project}/><small>{r.official?t("原版"):r.source_mod}</small>{r.official&&<LockStatus label={t("原版国家已锁定")}/>}</button>)}</div></ListPanel>{draft&&editorHost&&createPortal(<div className="editor-shell is-open"><SidebarResize editor/><aside className="editor"><div className="editor-head"><strong>{draft.official?t("查看原版国家"):draft.original_tag?t("编辑国家"):t("新增国家")}</strong><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={t("关闭国家编辑")} disabled={busy} onClick={()=>setDraft(null)}/></div><div className="editor-scroll asset-fields">{[['tag',t("国家 TAG")],['zh',t("中文全称")],['short_zh',t("中文简称")],['en',t("英文全称")],['short_en',t("英文简称")],...(!draft.official?[['source_mod',t("来源 Mod")]]:[])].map(([key,label])=><Field key={key} label={label}><Input disabled={busy} readOnly={draft.official} value={draft[key]||''} onChange={(_,d)=>setDraft({...draft,[key]:key==='tag'?d.value.toUpperCase():d.value})}/></Field>)}{draft.image&&<img className="country-flag-preview" src={draft.image} alt={t("国旗预览")}/>}{!draft.official&&<Field label={t("国旗（至少 82×52）")}><div className="drop-zone" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();void flag(e.dataTransfer.files[0]);}}>{t("拖入国旗或选择文件")}<input aria-label={t("选择国家国旗")} type="file" accept="image/png,image/jpeg,image/webp" onChange={e=>void flag(e.target.files?.[0])}/></div></Field>}</div><div className="editor-foot"><Button disabled={busy} onClick={()=>setDraft(null)}>{t("取消")}</Button><Button appearance="primary" disabled={busy||(draft.official&&state.countries.some(c=>c.source_tag===draft.tag))} data-panel-save data-panel-edited={panelEdited} onClick={save}>{busy&&<LoadingRing/>}{draft.official?t("加入模型国家列表"):t("保存")}</Button></div></aside></div>,editorHost)}</>;
}
