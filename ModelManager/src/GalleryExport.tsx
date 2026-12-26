import {useEffect,useRef,useState} from 'react';
import {ArrowDownload16Regular,Copy16Regular,Grid20Regular} from '@fluentui/react-icons';
import {names,LanguageOptions} from './GalleryCards';
import {galleryLanguage,useGalleryCard,type GalleryData} from './ModelGallery';
import {exportGallery} from './GallerySheet';
import {useFlagYears} from './FlagYearSettings';
import {t,uiLanguage} from './i18n';
import type {ModelView} from './modelPosition';

declare global {
 interface Window {copyGalleryPng?:(png:Uint8Array)=>Promise<void>}
}

type Props={
 data:GalleryData;view:ModelView;changeView:(v:ModelView)=>void;
 current:boolean;filterAvailable:boolean;changeScope:(value:boolean)=>void;
};
type Preview=Awaited<ReturnType<typeof exportGallery>>&{url:string;name:string};

export default function GalleryExport({data,view,changeView,current,filterAvailable,changeScope}:Props){
 const {groups,state}=data;
 const card=useGalleryCard(data);
 const en=uiLanguage()==='en';
 const stage=useRef<HTMLDivElement>(null);
 const controller=useRef<AbortController|null>(null);
 const [scope,setScope]=useState('all');
 const [columns,setColumns]=useState(5);
 const [lang,setLang]=useState(galleryLanguage);
 const [withFlags,setFlags]=useState(!!state.project.icon_flags);
 const globalYears=useFlagYears();
 const [years,setYears]=useState(globalYears);
 const [progress,setProgress]=useState<number>();
 const [preview,setPreview]=useState<Preview>();
 const [zoom,setZoom]=useState(false);
 const [message,setMessage]=useState('');
 const selected=groups.filter(g=>scope==='all'||scope===g.key);
 const count=selected.reduce((n,g)=>n+g.rows.length,0);
 const mode=t(view==='game'?'游戏定位':'现实定位');
 const busy=progress!==undefined;
 useEffect(()=>()=>controller.current?.abort(),[]);
 useEffect(()=>()=>{if(preview)URL.revokeObjectURL(preview.url);},[preview]);

 function reset(){
   setPreview(undefined);setMessage('');setZoom(false);
 }
 async function generate(){
   if(!count||controller.current)return;
   const job=controller.current=new AbortController();
   setProgress(0);reset();
   try{
     const result=await exportGallery({parent:stage.current!,groups:selected,language:lang,columns,
       card:row=>card(row,withFlags,years),progress:setProgress,signal:job.signal});
     if(job.signal.aborted)return;
     const name=[state.project.name||'Pro',mode,scope==='all'?'III':names(selected[0],lang)[0],
       lang,withFlags?'flags':'',years?'era':'',count].filter(Boolean).join('-').replace(/[\\/:*?"<>|]/g,'_').slice(0,156)+'.png';
     const url=URL.createObjectURL(result.blob);
     const image=new Image();
     image.src=url;
     try{await image.decode();}catch(error){URL.revokeObjectURL(url);throw error;}
     if(job.signal.aborted)URL.revokeObjectURL(url);
     else setPreview({...result,url,name});
   }catch(error){
     if(!job.signal.aborted)setMessage((en?'Preview failed. ':'预览失败。')+String(error));
   }finally{
     controller.current=null;setProgress(undefined);
   }
 }
 function save(){
   if(!preview)return;
   const link=document.createElement('a');
   link.href=preview.url;
   link.download=preview.name;
   link.click();
 }
 async function share(){
   if(!preview)return;
   const files=[new File([preview.blob],preview.name,{type:'image/png'})];
   try{
     if(navigator.canShare?.({files})){
       await navigator.share({files});
     }else{
       if(window.copyGalleryPng)await window.copyGalleryPng(new Uint8Array(await preview.blob.arrayBuffer()));
       else await navigator.clipboard.write([new ClipboardItem({'image/png':preview.blob})]);
       setMessage(en?'Image copied. Paste it to share.':'图片已复制，可粘贴分享。');
     }
   }catch(error){
     if((error as Error).name!=='AbortError')setMessage(en?'Cannot share here. Save the PNG to share it.':'无法直接分享，请保存 PNG 后发送。');
   }
 }
 return <div className="project-settings">
  <section className="grid-output">
   <h2><Grid20Regular/>{en?'Grid image':'宫格长图'}</h2>
   <fieldset disabled={busy} onChange={reset}>
     <label>{en?'Models':'型号范围'}
       <select value={current?'current':'all'} data-gallery-range onChange={e=>{setScope('all');changeScope(e.target.value==='current');}}>
         {filterAvailable&&<option value="current">{en?'Current selection filters':'当前筛选结果'}</option>}
         <option value="all">{en?'Entire project':'整个项目'}</option>
       </select>
     </label>
     <label>{en?'Group by':'定位方式'}
       <select value={view} data-gallery-view onChange={e=>{setScope('all');changeView(e.target.value as ModelView);}}>
         <option value="reality">{t('现实定位')}</option><option value="game">{t('游戏定位')}</option>
       </select>
     </label>
     <label>{en?'Level III':'III 级分类'}
       <select value={scope} data-gallery-scope onChange={e=>setScope(e.target.value)}>
         <option value="all">{en?'All, including collapsed groups':'全部分类（含已折叠）'}</option>
         {groups.map(g=><option key={g.key} value={g.key}>{[g.code,names(g,lang)[0]].filter(Boolean).join(' · ')} ({g.rows.length})</option>)}
       </select>
     </label>
     <label>{en?'Columns':'每行列数'}
       <select value={columns} data-gallery-columns onChange={e=>setColumns(Number(e.target.value))}>
         {[3,4,5,6,7,8].map(n=><option value={n} key={n}>{n}</option>)}
       </select>
     </label>
     <div>{en?'Languages':'显示语言'}<LanguageOptions value={lang} change={setLang}/></div>
     <label>{en?'Add origin flags':'添加来源国旗'}<input type="checkbox" data-gallery-flags checked={withFlags} onChange={e=>setFlags(e.target.checked)}/></label>
     <label>{t('按年份显示国旗和国名')}<input type="checkbox" data-gallery-years checked={years} onChange={e=>setYears(e.target.checked)}/></label>
   </fieldset>
   <p>{[selected.length+(en?' groups':' 个分类'),(busy?progress+' / ':'')+count+' '+t('个单位'),'PNG · 2×'].join('  ·  ')}</p>
   {busy&&<progress value={progress} max={count}/>}
   {preview?<><p>{preview.width} × {preview.height}{preview.missing?' · '+preview.missing+(en?' missing icons':' 个图标缺失'):''}</p>
     <footer>
       <button type="button" data-gallery-share onClick={share}><Copy16Regular/>{en?'Share / copy':'分享 / 复制图片'}</button>
       <button type="button" className="primary" data-gallery-save onClick={save}><ArrowDownload16Regular/>{en?'Save PNG':'保存 PNG'}</button>
     </footer>
   </>:busy?<button type="button" data-gallery-cancel onClick={()=>controller.current?.abort()}>{t('取消')}</button>:
    <button type="button" className="primary" data-gallery-generate disabled={!count} onClick={generate}>{en?'Generate preview':'生成预览'}</button>}
   <p role="status" data-gallery-progress>{message}</p>
   <div ref={stage} className="model-gallery gallery-output-stage"/>
  </section>
  {preview?(
     <div className="gallery-preview">
       <button type="button" aria-label={en?'Toggle actual size':'切换原图大小'} aria-pressed={zoom} onClick={()=>setZoom(!zoom)}>
         <img src={preview.url} alt={en?'Grid preview':'宫格长图预览'} data-gallery-preview/>
       </button>
     </div>
  ):<div className="gallery-empty">
    <Grid20Regular/>
    <strong>{en?'Grid preview':'长图预览'}</strong>
    <span>{!count?t('没有符合条件的单位。'):busy?(en?'Generating preview…':'正在生成预览…'):
      (en?'Generate a preview to save or share the image.':'生成预览后可保存或分享图片。')}</span>
  </div>}
 </div>;
}
