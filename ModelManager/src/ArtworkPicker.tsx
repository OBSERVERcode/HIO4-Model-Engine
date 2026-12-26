import {countryLabel} from './countries';
import {useEffect,useRef,useState,type ReactNode} from 'react';
import {Button} from '@fluentui/react-components';
import {useProjectId,type Row} from './api';
import {localizeMessage,useUiLanguage} from './i18n';
import PathField from './PathField';
import {readImage} from './ImportTextures';

type Props={
 label:string;caption:string;value:string;items:[string,string][];icons?:Row[];models?:Map<string,Row>;
 choose:(id:string,local?:HTMLCanvasElement)=>void;
 preview:(id:string)=>ReactNode;
 render?:(current:boolean,close:()=>void)=>ReactNode;
 upload?:(busy:boolean,setBusy:(value:boolean)=>void,close:()=>void)=>ReactNode;
 clear?:()=>void;kind:'icon'|'blueprint'|'background';saved?:boolean
};

export default function ArtworkPicker({label,caption,value,items,icons,models,choose,preview,render,upload,clear,kind,saved}:Props){
 const en=useUiLanguage()==='en';
 const dialog=useRef<HTMLDialogElement>(null);
 const [mode,setMode]=useState(''),[search,setSearch]=useState('');
 const [picked,pick]=useState('');
 const project=useProjectId();
 const [busy,setBusy]=useState(false);
 const options:[string,string][]=[...items];
 if(icons)options.push(['gallery',en?'Existing icons':'选现有图标']);
 const close=()=>dialog.current?.close();
 const commit=(id:string,local?:HTMLCanvasElement)=>{choose(id,local);close()};
 const open=()=>{
  setMode(items.some(([id])=>id===value)?value:icons?.some(i=>i.icon_uid===value)?'gallery':'host');
  pick(value);setSearch('');dialog.current?.showModal();
 };
 const modelOf=(i:Row)=>models?.get(i.model_uid);
 const filename=(i:Row)=>i.relative_path.split(/[\\/]/).pop();
 const query=search.trim().toLowerCase();
 const gallery=mode==='gallery'?icons?.filter(i=>!query||
   [i.game_tag&&countryLabel(i.game_tag,'zh'),i.game_tag&&countryLabel(i.game_tag,'en'),i.relative_path,modelOf(i)?.name_zh,modelOf(i)?.name_en].join(' ').toLowerCase().includes(query)):[];
 const selected=gallery?.find(i=>i.icon_uid===picked);
 const url=(i:Row)=>i.url||(i.resource_uid?'/api/resource?project='+encodeURIComponent(project)+'&uid='+encodeURIComponent(i.resource_uid)+'&preview=1':'');
 return <>
  <button type="button" data-art-edit={kind} aria-haspopup="dialog" aria-label={label} value={value} onClick={open}>{caption}</button>
  <dialog className="gi-print-picker" data-picker={kind} ref={dialog} aria-label={label}
   onCancel={e=>{if(busy)e.preventDefault()}} onClose={e=>{if(!e.currentTarget.open)setMode('')}}
   onClick={e=>{if(e.target===e.currentTarget&&!busy)close()}}>
   <div className="gi-caption"><strong>{label}</strong>
    <button disabled={busy} aria-label={en?'Close':'关闭'} onClick={close}>×</button></div>
   <div className="gi-picker-body">
    <div className="gi-picker-options">
     {options.map(([id,text])=><button type="button" key={id} value={id} disabled={busy}
       aria-pressed={mode===id} onClick={()=>setMode(id)}>{text}</button>)}
    </div>
    <div className="gi-picker-detail" key={mode} data-mode={mode}>
     {mode==='gallery'?<>
       <input type="search" data-art-search placeholder={en?'Search country, model or file':'搜索国家、型号或文件名'} value={search} onChange={e=>setSearch(e.target.value)}/>
       <div className="gi-gallery">{gallery?.map(i=><button type="button" key={i.icon_uid} title={i.relative_path}
         value={i.icon_uid} aria-pressed={picked===i.icon_uid} onClick={()=>pick(i.icon_uid)}>
         <GalleryImage url={url(i)}/>
         <span>{i.game_tag} · {filename(i)}</span></button>)}
        {!gallery?.length&&<p>{en?'No matching icons':'没有匹配的图标'}
         {search&&<Button appearance="subtle" onClick={()=>setSearch('')}>{en?'Clear search':'清空搜索'}</Button>}</p>}</div>
       <div className="gallery-footer">
         {selected?<><GalleryImage url={url(selected)}/><small title={selected.relative_path}>{filename(selected)}</small></>:
           <small>{en?'Select an icon to preview':'选择图标以预览'}</small>}
         <Button onClick={close}>{en?'Cancel':'取消'}</Button>
         <Button appearance="primary" disabled={!selected} data-art-use onClick={()=>commit(picked)}>{en?'Apply':'应用'}</Button>
       </div>
     </>:mode==='import'?upload?.(busy,setBusy,close):
       mode==='high-model'||mode==='render'?<>
        {saved&&mode==='high-model'&&<Button data-art-use onClick={()=>commit(mode)}>{en?'Use saved render':'使用已保存的渲染图'}</Button>}
        {render?.(mode==='render',close)}
       </>:mode&&<ImageChoice kind={kind} choose={local=>commit(mode,local)}>{preview(mode)}</ImageChoice>}
     {clear&&mode==='high-model'&&<Button data-high-clear={kind} onClick={()=>{clear();close()}}>{en?'Clear current render':'取消当前渲染图'}</Button>}
    </div>
   </div>
  </dialog>
 </>;
}

function GalleryImage({url}:{url:string}){
 const [failed,fail]=useState('');
 return url&&url!==failed?<img loading="lazy" src={url} alt="" onError={()=>fail(url)}/>:<span aria-hidden>—</span>;
}

function ImageChoice({kind,choose,children}:{kind:Props['kind'];choose:(local?:HTMLCanvasElement)=>void;children:ReactNode}){
 const en=useUiLanguage()==='en',project=useProjectId();
 const [path,setPath]=useState(''),[image,setImage]=useState<HTMLCanvasElement>(),[error,setError]=useState('');
 useEffect(()=>{
  if(!path)return;
  const controller=new AbortController();
  const timer=setTimeout(async()=>{
   let url='';
   try{
    url=await readImage(path.trim().replace(/^"|"$/g,''),project,controller.signal);
    const img=new Image();img.src=url;await img.decode();
    if(controller.signal.aborted)return;
    const scale=Math.min(1,1016/img.width,496/img.height);
    const canvas=document.createElement('canvas');
    canvas.width=Math.max(1,Math.round(img.width*scale));canvas.height=Math.max(1,Math.round(img.height*scale));
    canvas.getContext('2d')!.drawImage(img,0,0,canvas.width,canvas.height);setImage(canvas);
   }catch(e){if(!controller.signal.aborted)setError(localizeMessage(String(e)))}
   finally{if(url)URL.revokeObjectURL(url)}
  },180);
  return ()=>{clearTimeout(timer);controller.abort()};
 },[path,project]);
 return <>
  <PathField kind="texture" label={en?'Optional replacement · DDS / TGA':'可选替换图片 · DDS / TGA'} value={path}
    onChange={v=>{if(v!==path){setPath(v);setImage(undefined);setError('')}}} error={error}/>
  <div className="gi-art-sample">{image?<img alt="" src={image.toDataURL()}/>:children}</div>
  {path&&<small>{kind==='icon'?(en?'Preview only. Import a DDS to add it to the project.':'仅临时预览。要将 DDS 写入项目，请选“图标导入”。'):
    (en?'Saved with the project for preview only.':'替换图随项目保存，仅用于预览。')}</small>}
  <div className="gallery-footer"><Button onClick={e=>e.currentTarget.closest('dialog')?.close()}>{en?'Cancel':'取消'}</Button>
  <Button appearance="primary" data-art-use disabled={!!path&&!image} onClick={()=>choose(image)}>{en?'Apply':'应用'}</Button></div>
 </>;
}
