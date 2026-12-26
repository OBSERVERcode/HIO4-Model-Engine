import LoadingRing from './LoadingRing';
import './workshop.css';
import {BBEditor} from './BBEditor';
import {Button,Checkbox,Field,Input} from '@fluentui/react-components';
import {useEffect,useRef,useState,type DragEvent} from 'react';
import {t} from './i18n';
import Select from './SearchSelect';
import type {Row} from './api';

declare global { interface Window {
 workshopPreview?:(kind:'image'|'markdown',path:string)=>Promise<any>;
 submitWorkshopText?:(target:string,game:string,entries:Row[])=>Promise<string>;
}}
const names:Record<string,string>={zh:'简体中文',en:'English',tchinese:'繁體中文',japanese:'日本語',koreana:'한국어',french:'Français',german:'Deutsch',spanish:'Español',latam:'Español (Latinoamérica)',brazilian:'Português (Brasil)',portuguese:'Português',russian:'Русский',polish:'Polski',italian:'Italiano',turkish:'Türkçe',ukrainian:'Українська',dutch:'Nederlands',swedish:'Svenska',thai:'ไทย',vietnamese:'Tiếng Việt',indonesian:'Bahasa Indonesia',czech:'Čeština',danish:'Dansk',finnish:'Suomi',greek:'Ελληνικά',hungarian:'Magyar',norwegian:'Norsk',romanian:'Română',bulgarian:'Български'};
export const workshopDefaults={cover:'auto',image:'',language:'none',markdown_zh:'',markdown_en:'',gallery:[] as string[],titles:{} as Row,descriptions:{} as Row,item_id:''};
export function workshopValue(project?:Row){
 const data={...workshopDefaults,...project?.workshop};
 const languages:string[]=data.languages??(data.language==='both'?['zh','en']:data.language==='none'?[]:[data.language]);
 return {...data,languages};
}
function heading(text:string){
 return (text.match(/^#[ \t]+(.+)$/m)?.[1]||text.match(/^\[h[12]\](.+?)\[\/h[12]\]/im)?.[1]||'').trim();
}
type Props={value:Row;onChange:(next:Row)=>void};
function dropped(e:DragEvent){
 return Array.from(e.dataTransfer.files).map(f=>window.physicalFiles?.pathFor(f)||'').filter(Boolean);
}
function Picture({file}:{file:string}){
 const [img,setImg]=useState<Row|null|undefined>();
 useEffect(()=>{let active=true;setImg(undefined);
 if(file)Promise.resolve(window.workshopPreview?.('image',file)).then(r=>{if(active)setImg(r||null)}).catch(()=>{if(active)setImg(null)});
 return ()=>{active=false};
 },[file]);
 return img?<><img alt={file.split(/[\\/]/).pop()} draggable={false} src={img.url}/><small>{img.width} × {img.height}</small></>:<span>{!file?t('拖入封面'):img===null?t('无法读取图片'):<><LoadingRing/> {t('加载中')}</>}</span>;
}
export function WorkshopMedia({value:v,onChange,utt}:Props&{utt:boolean}){
 const list:string[]=v.gallery;
 const [mark,setMark]=useState(-1),[error,setError]=useState(''),[focus,setFocus]=useState('');
 const strip=useRef<HTMLDivElement>(null);
 const cover=v.cover==='custom'?v.image:v.cover==='none'?'':v.cover==='auto'?(utt?'zh':''):v.cover;
 function add(paths:string[],at:number){
  if(!paths.length)return;
  if(paths.some(p=>!/\.(png|jpe?g)$/i.test(p))){setError(t('请选择 PNG 或 JPEG 图片'));return;}
  setError('');
  if(at<0){onChange({...v,cover:'custom',image:paths[0]});return;}
  const next=[...list];next.splice(at,0,...paths);
  onChange({...v,gallery:next});
 }
 async function pick(at:number){
  const files=await window.physicalFiles?.choose(at<0?'cover':'gallery',at<0?v.image:'');
  if(files)add(files,at);
 }
 function move(from:number,to:number){
  if(from<0||from>=list.length)return;
  const next=[...list],item=next.splice(from,1)[0];
  next.splice(to>from?to-1:to,0,item);onChange({...v,gallery:next});
 }
 function target(e:DragEvent){
  const items=strip.current!.querySelectorAll<HTMLElement>('.ws-tile');
  const i=Array.from(items).findIndex(n=>{const r=n.getBoundingClientRect();return e.clientX<r.left+r.width/2});
  return i<0?list.length:i;
 }
 return <section className="card ws-media">
  <strong>{t('创意工坊媒体')}</strong>
  <div className="ws-top">
   <button className="ws-image ws-cover" aria-label={t('选择封面')} onClick={()=>pick(-1)}
    onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();add(dropped(e),-1)}}><Picture file={cover}/></button>
   <div className="ws-options">
    <Field label={t('Mod 与创意工坊共用封面')}><Select value={v.cover} onChange={e=>onChange({...v,cover:e.target.value})}>
     <option value="auto">{t('默认（UTT 具名补丁使用中文封面）')}</option>
     <option value="zh">{t('UTT 中文封面')}</option><option value="en">{t('UTT 英文封面')}</option>
     <option value="custom">{t('选择本地图片')}</option><option value="none">{t('不附带封面')}</option>
    </Select></Field>
    <div><Button onClick={()=>pick(-1)}>{t('上传封面')}</Button></div>
    <small>{t('生成时将原图写入 Mod 根目录，并在描述文件中指定封面。所有语言共用。')}</small>
    {v.cover==='custom'&&<small style={{overflowWrap:'anywhere'}}>{v.image||t('请选择封面')}</small>}
   </div>
  </div>
  <div className="cardhead"><strong>{t('介绍图片')} · {list.length}</strong><Button onClick={()=>pick(list.length)}>{t('添加图片')}</Button></div>
  <small>{t('左右滚动查看，拖动图片调整顺序。点击间隙中的 + 或从文件夹拖入即可插入。')}</small>
  <div ref={strip} className="ws-strip" onDragOver={e=>{
    e.preventDefault();setMark(target(e));const r=e.currentTarget.getBoundingClientRect();
    if(e.clientX<r.left+35)e.currentTarget.scrollLeft-=15;
    if(e.clientX>r.right-35)e.currentTarget.scrollLeft+=15;
   }} onDragLeave={e=>{if(!(e.relatedTarget instanceof Node)||!e.currentTarget.contains(e.relatedTarget))setMark(-1)}}
   onDrop={e=>{e.preventDefault();const pos=target(e);setMark(-1);const id=e.dataTransfer.getData('application/x-studio-preview');
    if(/^\d+$/.test(id))move(Number(id),pos);else add(dropped(e),pos)}}>
   {list.map((path,i)=><div key={i+'_'+path} className="ws-slot">
    <button className={'ws-insert '+(mark===i?'active':'')} aria-label={t('在此插入')+' '+(i+1)} onClick={()=>pick(i)}>+</button>
    <div className="ws-tile" draggable onDragStart={e=>{e.dataTransfer.setData('application/x-studio-preview',String(i));e.dataTransfer.effectAllowed='move'}} onDragEnd={()=>setMark(-1)}>
     <button className="ws-image" title={path} onClick={()=>setFocus(path)}><Picture file={path}/></button>
     <div><b>{i+1}</b><button aria-label={t('左移')} disabled={!i} onClick={()=>move(i,i-1)}>←</button><button aria-label={t('右移')} disabled={i===list.length-1} onClick={()=>move(i,i+2)}>→</button><button aria-label={t('移除图片')} onClick={()=>onChange({...v,gallery:list.filter((_,j)=>i!==j)})}>×</button></div>
    </div>
   </div>)}
   <button className={'ws-insert ws-last '+(mark===list.length?'active':'')} onClick={()=>pick(list.length)}>+ {list.length?'':t('拖入或选择介绍图片')}</button>
  </div>
  {error&&<span role="alert">{error}</span>}
  {focus&&<dialog className="ws-full" ref={n=>{if(n&&!n.open)n.showModal()}} onClose={()=>setFocus('')} onClick={()=>setFocus('')}><div className="ws-image"><Picture file={focus}/></div></dialog>}
 </section>;
}
export function WorkshopSettings({value:v,onChange,modName,game,dirty}:Props&{modName:string;game:string;dirty:boolean}){
 const [lang,setLang]=useState<string>(v.languages[0]||'zh');
 const [fileBody,setFileBody]=useState(''),[message,setMessage]=useState(''),[sending,setSending]=useState(false);
 const enabled:string[]=v.languages;
 const path=v['markdown_'+lang]||'';
 useEffect(()=>{let active=true;setFileBody('');setMessage('');
 if(path)window.workshopPreview?.('markdown',path).then(text=>{if(active){if(text===null)setMessage(t('说明文件无法读取'));else setFileBody(text)}});
 return ()=>{active=false};
 },[path,lang]);
 function patch(data:Row,include=true){
  const languages=include?[...new Set([...enabled,lang])]:enabled.filter(l=>l!==lang);
  onChange({...v,...data,languages,language:languages.includes('zh')?(languages.includes('en')?'both':'zh'):languages.includes('en')?'en':'none'});
 }
 async function importFile(file:string){
  if(!file)return;
  const text=await window.workshopPreview?.('markdown',file);
  if(!text?.trim()){setMessage(t('说明文件无法读取'));return;}
  const first=heading(text);
  patch({['markdown_'+lang]:file,descriptions:{...v.descriptions,[lang]:''},titles:{...v.titles,[lang]:v.titles[lang]||first||''}});
 }
 async function submit(){
  setSending(true);setMessage('');
  try{
   const entries=[];
   for(const key of enabled){
    const body=v.descriptions[key]?.trim()||await window.workshopPreview?.('markdown',v['markdown_'+key]||'');
    if(!body?.trim())throw Error(names[key]+' · '+t('请先填写介绍或导入文件'));
    entries.push({lang:key,title:v.titles[key]?.trim()||heading(body)||modName,description:body.trim()});
   }
   setMessage(await window.submitWorkshopText!(v.item_id,game,entries));
  }catch(e){setMessage(String(e))}finally{setSending(false)}
 }
 return <section className="workshop-settings">
  <strong>{t('创意工坊本地化')} · {enabled.length}</strong>
  <div className="ws-chips">{enabled.map(key=><Button key={key} size="small" appearance={key===lang?'primary':'secondary'} onClick={()=>setLang(key)}>{names[key]}</Button>)}</div>
  <Field label={t('编辑语言')}><Select value={lang} onChange={e=>setLang(e.target.value)}>{Object.entries(names).map(([k,label])=><option key={k} value={k}>{label}</option>)}</Select></Field>
  <Checkbox checked={enabled.includes(lang)} label={t('包含此语言')} onChange={(_,d)=>patch({},!!d.checked)}/>
  <Field label={t('创意工坊标题')}><Input data-workshop-title value={v.titles[lang]??heading(fileBody)} placeholder={heading(v.descriptions[lang]||fileBody)||modName} onChange={(_,d)=>patch({titles:{...v.titles,[lang]:d.value}})}/></Field>
  <div onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();void importFile(dropped(e)[0])}}>
   <BBEditor language={names[lang]} text={v.descriptions[lang]||fileBody} onChange={body=>patch({descriptions:{...v.descriptions,[lang]:body},['markdown_'+lang]:''})}/>
  </div>
  <div><Button onClick={async()=>{const files=await window.physicalFiles?.choose('markdown',path);if(files?.length)await importFile(files[0])}}>{t('导入说明文件')}</Button></div>
  {path&&<small style={{overflowWrap:'anywhere'}}>{path}</small>}
  <small>{t('填写或导入会自动启用该语言。标题留空取介绍标题或 Mod 名称。编辑导入的介绍只修改项目副本。')}</small>
  <details className="ws-sync"><summary>{t('同步到已有 Steam 创意工坊条目')}</summary>
   <small>{t('保存后可向已有条目提交各语言标题和介绍。图片在本地按顺序导出，需通过工坊页面上传。')}</small>
   <Field label={t('创意工坊条目 ID')}><Input value={v.item_id} onChange={(_,d)=>onChange({...v,item_id:d.value.trim()})}/></Field>
   <Button disabled={!window.submitWorkshopText||dirty||sending||!enabled.length||!/^[1-9]\d{0,19}$/.test(v.item_id)} onClick={submit}>{sending&&<LoadingRing/>}{sending?t('正在提交…'):t('核对并提交多语言文本')}</Button>
  </details>
  {message&&<div role="status">{message}</div>}
 </section>;
}

