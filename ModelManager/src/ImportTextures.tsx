import IconFrame from './IconFrame';
import LoadingRing from './LoadingRing';
import {useEffect,useState} from 'react';
import {Button,Field} from '@fluentui/react-components';
import {TGALoader} from 'three/addons/loaders/TGALoader.js';
import {useProjectId,type Row} from './api';
import PathField from './PathField';
import {t} from './i18n';

export const channels:Record<string,string>={diffuse:'颜色',normal:'法线',specular:'高光'};
export const leaf=(p:string)=>p?.split(/[\\/]/).pop()||'';
export type Picture={path:string;label:string};

export async function readImage(path:string,id:string,signal:AbortSignal,kind:"texture"|"cover"="texture"){
 const res=await fetch('/api/import-image?project='+encodeURIComponent(id),{
   method:'POST',body:JSON.stringify({path,kind}),headers:{'Content-Type':'application/json'},signal
 });
 if(!res.ok)throw Error((await res.json()).error||t('无法读取贴图'));
 if(!/\.tga$/i.test(path))return URL.createObjectURL(await res.blob());
 const {data,width,height}=new TGALoader().parse(await res.arrayBuffer());
 if(!data||!width||!height)throw Error(t('无法读取贴图'));
 const canvas=document.createElement('canvas');
 canvas.width=width;canvas.height=height;
 const ctx=canvas.getContext('2d')!;
 const pixels=ctx.createImageData(width,height);
 pixels.data.set(data);ctx.putImageData(pixels,0,0);
 const blob=await new Promise<Blob>((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error(t('无法读取贴图')))));
 return URL.createObjectURL(blob);
}

export function TextureImage({path,label,small=false,equipment=false,cover=false}:{cover?:boolean;path:string;label:string;small?:boolean;equipment?:boolean}){
 const project=useProjectId();
 const [src,setSrc]=useState(''),[error,setError]=useState(''),[dimensions,setDimensions]=useState('');
 useEffect(()=>{
   setSrc('');setError('');setDimensions('');
   if(!path)return;
   const controller=new AbortController();
   let uri='';
   const timer=setTimeout(()=>readImage(path,project,controller.signal,cover?"cover":"texture").then(url=>{
     if(controller.signal.aborted)URL.revokeObjectURL(url);
     else{uri=url;setSrc(url);}
   }).catch(e=>{if(!controller.signal.aborted)setError(String(e));}),180);
   return ()=>{clearTimeout(timer);controller.abort();if(uri)URL.revokeObjectURL(uri);};
 },[path,project,cover]);
 const image=<img alt={label} src={src} onError={()=>{setSrc('');setError(t('无法读取图片'))}} onLoad={e=>setDimensions(e.currentTarget.naturalWidth+' × '+e.currentTarget.naturalHeight)}/>;
 return <div className={small?'texture-thumb':'texture-original'} title={error||path}>
  {src?(equipment?<IconFrame>{image}</IconFrame>:image)
   :<span>{path&&!error&&<LoadingRing/>}{small?(error?(cover?t('无法读取图片'):'!'):path?null:'+'):(error||t(path?'正在读取贴图…':'请选择纹理文件'))}</span>}
  {!small&&src&&<small>{leaf(path)} · {dimensions}</small>}
 </div>;
}

export function TextureInputs({materials,pending,slot,select,update,show}:{
 materials:Row[];pending:Row;slot:number;select:(i:number)=>void;
 update:(materials:Row[],pending:Row)=>void;show:(p:Picture)=>void;
}){
 const mat=materials[slot]||pending;
 const waiting=Object.keys(channels).some(k=>pending[k]);
 const [warning,warn]=useState('');
 function assign(patch:Row){
   warn('');
   if(!materials.length)update([],{...pending,...patch});
   else update(materials.map((m,i)=>i===slot?{...m,...patch}:m),pending);
 }
 async function choose(){
   const files=await window.physicalFiles?.choose('textures',mat.diffuse||'');
   if(!files?.length)return;
   const matches:Record<string,string[]>={diffuse:[],normal:[],specular:[]};
   const unmatched:string[]=[];
   for(const p of files){
     const stem=leaf(p).replace(/\.(dds|tga)$/i,'');
     const ch=/(?:^|[._ -])(normal|norm|nrm|n)$/i.test(stem)?'normal':
       /(?:^|[._ -])(specular|spec|s)$/i.test(stem)?'specular':
       /(?:^|[._ -])(diffuse|albedo|diff|color|d)$/i.test(stem)?'diffuse':'';
     if(ch)matches[ch].push(p);else unmatched.push(leaf(p));
   }
   const patch:Row={};
   for(const [k,list] of Object.entries(matches)){
     if(list.length===1)patch[k]=list[0];
     else if(list.length>1)unmatched.push(...list.map(leaf));
   }
   if(Object.keys(patch).length)assign(patch);
   if(unmatched.length)warn(t('请按通道手动选择')+' · '+unmatched.join('、'));
 }
 return <section className="scene-section texture-inputs" data-texture-inputs>
   <div className="scene-row"><strong>{t('贴图导入')}</strong>
    <small>DDS / TGA</small>
    <Button size="small" disabled={!window.physicalFiles} onClick={choose}>{t('多选识别')}</Button></div>
   {materials.length>1?<Field label={t('当前材质槽')}><select value={slot} onChange={e=>{select(Number(e.target.value));warn('');}}>
     {materials.map((m,i)=><option key={i} value={i}>{m.name} [{m.index}] {m.required.some((k:string)=>!m[k])?' · '+t('待补齐'):''}</option>)}
   </select></Field>:<small>{materials.length?mat.name+' ['+mat.index+']':t('可先选贴图。单材质网格会自动使用，多材质网格请指定材质槽。')}</small>}
   {materials.length>0&&waiting&&<div className="scene-waiting">
     <small>{Object.keys(channels).filter(k=>pending[k]).map(k=>leaf(pending[k])).join(' · ')}</small>
     <Button size="small" onClick={()=>update(materials.map((m,i)=>i===slot?{...m,...Object.fromEntries(Object.entries(pending).filter(([,path])=>path))}:m),{})}>{t('应用到当前材质槽')}</Button>
     <Button size="small" onClick={()=>update(materials,{})}>{t('放弃预选')}</Button>
   </div>}
   {Object.entries(channels).map(([k,label])=><div className="texture-row" key={k} data-channel={k}>
    <button type="button" aria-label={t('预览')+' '+t(label)} disabled={!mat[k]} onClick={()=>show({path:mat[k],label:t(label)})}>
      <TextureImage small path={mat[k]||''} label={t(label)}/>
    </button>
    <PathField label={t(label)} kind="texture" required={!!mat.required?.includes(k)} value={mat[k]||''}
      onChange={p=>assign({[k]:p})}/>
   </div>)}
   {warning&&<small role="alert">{warning}</small>}
 </section>;
}
