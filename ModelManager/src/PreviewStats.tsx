import {savePreference} from './preferences';
import LoadingRing from './LoadingRing';
import {useEffect,useId,useRef,useState} from 'react';
import {ChevronDown12Regular,Dismiss16Regular} from '@fluentui/react-icons';
import * as THREE from 'three';
import {uiLanguage} from './i18n';

type TextureRow={key?:string;name:string;channels:string[];width?:number;height?:number;bytes?:number;missing?:boolean};
type Stats={triangles:number;vertices:number;meshes:number;attachments:number;textures:TextureRow[]};
const maps: [string,string][]=[['map','diffuse'],['normalMap','normal'],['specularMap','specular'],
 ['roughnessMap','roughness'],['metalnessMap','metalness'],['emissiveMap','emissive'],['aoMap','occlusion'],['alphaMap','alpha']];

// Count displayed geometry once, independent of animation frames, shadow passes and camera angle.
export function previewStats(object:THREE.Object3D):Stats{
 const textures=new Map<string,TextureRow>();
 let triangles=0,vertices=0,meshes=0,attachments=0;
 object.traverseVisible(node=>{
  if(!(node instanceof THREE.Mesh))return;
  const materials:THREE.Material[]=Array.isArray(node.material)?node.material:[node.material];
  const geometry=node.geometry as THREE.BufferGeometry;
  const position=geometry.getAttribute('position');
  if(!position||!materials.some(m=>m.visible))return;
  const copies=node instanceof THREE.InstancedMesh?node.count:1;
  const count=geometry.index?.count??position.count;
  const {start,count:limit}=geometry.drawRange;
  const faces=Math.floor(Math.max(0,Math.min(count-start,limit))/3)*copies;
  triangles+=faces;vertices+=position.count*copies;meshes+=copies;
  if(node.userData.attachment)attachments+=faces;
  for(const material of materials){
   if(!material.visible)continue;
   for(const [slot,channel] of maps){
    const texture=Reflect.get(material,slot);
    if(!(texture instanceof THREE.Texture))continue;
    const key:string=texture.userData.previewKey||texture.source.uuid;
    let row=textures.get(key);
    if(!row){
     const image=texture.image;
     row={key,name:texture.userData.previewKey?.split(/[\\/]/).pop()||texture.name||'#'+(textures.size+1),
      channels:[],width:image?.naturalWidth||image?.width,height:image?.naturalHeight||image?.height,bytes:texture.userData.fileBytes};
     textures.set(key,row);
    }
    if(!row.channels.includes(channel))row.channels.push(channel);
   }
  }
 });
 return {triangles,vertices,meshes,attachments,textures:[...textures.values()]};
}

const integer=(n:number)=>n.toLocaleString('en-US');
const size=(r:TextureRow)=>r.width&&r.height?r.width+'×'+r.height:'—';
const bytes=(n:number)=>n>=1048576?(n/1048576).toFixed(2)+' MiB':n>=1024?(n/1024).toFixed(1)+' KiB':n+' B';
const prefs='hio4.preview.limits.v1';
function limits(){
 try{
  const v=JSON.parse(localStorage.getItem(prefs)||'null');
  if(Array.isArray(v)&&v.length===2&&v.every(n=>Number.isSafeInteger(n)&&n>=0))return v as number[];
 }catch{/* Use local defaults when settings are unavailable. */}
 return [50000,2048];
}
function mergeRows(loaded:TextureRow[],extra:TextureRow[]){
 const rows=loaded.map(t=>({...t}));
 for(const t of extra){
  const match=t.key&&rows.find(r=>r.key===t.key);
  if(match)match.channels=Array.from(new Set([...match.channels,...t.channels]));
  else rows.push(t);
 }
 return rows;
}

export default function PreviewStats({stats,project,uid,inline}:{stats:Stats;project:string;uid?:string;inline:boolean}){
 const en=uiLanguage()==='en';
 const id=useId();
 const anchor=useRef<HTMLButtonElement>(null),panel=useRef<HTMLDivElement>(null);
 const [open,setOpen]=useState(false),[threshold,setThreshold]=useState(limits);
 const [extra,setExtra]=useState<TextureRow[]|null>(),[error,setError]=useState(false);
 const text=(zh:string,eng:string)=>en?eng:zh;
 const title=text('模型统计','Model statistics');
 const channels:Record<string,string>={diffuse:'颜色',normal:'法线',specular:'高光',roughness:'粗糙度',metalness:'金属度',emissive:'自发光',occlusion:'环境光遮蔽',alpha:'透明度'};
 const rows=mergeRows(stats.textures,extra||[]);
 const dimensions=Array.from(new Set(stats.textures.map(size)));
 const summary=dimensions.length?dimensions.slice(0,2).join(' / ')+(dimensions.length>2?' +'+(dimensions.length-2):''):text('无贴图','No textures');
 const large=(r:TextureRow)=>threshold[1]>0&&Math.max(r.width||0,r.height||0)>threshold[1];
 const heavy=threshold[0]>0&&stats.triangles>threshold[0];
 const known=rows.filter(t=>!t.missing&&t.width&&t.height);
 const files=rows.filter(t=>t.bytes!=null);
 const partial=(n:number)=>n<rows.length?'≥ ':'';
 const visible=inline||open;
 useEffect(()=>{
  if(!visible||!uid||extra!==undefined)return;
  const abort=new AbortController();
  setError(false);
  fetch('/api/model-preview-details?project='+encodeURIComponent(project),{method:'POST',headers:{'Content-Type':'application/json'},
   body:JSON.stringify({model_uid:uid}),signal:abort.signal}).then(r=>r.json()).then(a=>{
    if(!a.ok)throw Error(a.error);
    if(!abort.signal.aborted)setExtra(a.result);
   }).catch(()=>{if(!abort.signal.aborted)setError(true);});
  return ()=>abort.abort();
 },[visible,uid,project,extra]);
 useEffect(()=>{
  if(inline){setOpen(false);return;}
  if(!open)return;
  const place=()=>{
   const el=panel.current,rect=anchor.current?.getBoundingClientRect();
   if(!el||!rect)return;
   el.style.left=Math.max(10,Math.min(rect.right-el.offsetWidth,innerWidth-el.offsetWidth-10))+'px';
   el.style.top=Math.max(10,Math.min(innerHeight-10-el.offsetHeight,
    rect.bottom+el.offsetHeight+8<innerHeight?rect.bottom+6:rect.top-el.offsetHeight-6))+'px';
  };
  place();
  const watch=new ResizeObserver(place);
  watch.observe(panel.current!);window.addEventListener('resize',place);
  return ()=>{watch.disconnect();window.removeEventListener('resize',place);};
 },[open,inline]);
 return <>
  {!inline&&<button ref={anchor} type="button" className="preview-summary" aria-expanded={open} aria-label={title+' · '+stats.triangles+' · '+summary}
   title={title+' · '+dimensions.join(' / ')} popoverTarget={id}>
   <span data-warn={heavy}>{text('三角面','Tris')} {integer(stats.triangles)}</span>
   <i/><span data-warn={stats.textures.some(large)}>{dimensions.length>0&&text('贴图 ','Maps ')}{summary}</span><ChevronDown12Regular/>
  </button>}
  <div key={inline?'sidebar':'popover'} id={id} ref={panel} popover={inline?undefined:'auto'} role="region" aria-label={title} className="preview-stats-panel"
   onToggle={e=>setOpen(e.currentTarget.matches(':popover-open'))} onChange={e=>e.stopPropagation()}>
   {inline?<h3>{title}</h3>:<header><strong>{title}</strong><button type="button" aria-label={text('收起统计','Close statistics')} onClick={()=>panel.current?.hidePopover()}><Dismiss16Regular/></button></header>}
   <div className="preview-stats-grid">
    <span>{text('三角面','Triangles')}<b data-warn={heavy}>{integer(stats.triangles)}</b></span>
    <span>{text('顶点','Vertices')}<b>{integer(stats.vertices)}</b></span>
    <span>{text('子网格','Meshes')}<b>{stats.meshes}</b></span>
   </div>
   {stats.attachments>0&&<small>{text('主体','Body')} {integer(stats.triangles-stats.attachments)} · {text('挂件','Attachments')} {integer(stats.attachments)}</small>}
   <strong>{text('贴图','Textures')} · {rows.length}</strong>
   {rows.map((r,i)=><div key={i} className="preview-map-line">
    <span title={r.name}>{r.name}</span><b data-warn={large(r)}>{r.missing?text('未找到','Missing'):size(r)}</b>
    <small>{r.channels.map(c=>en?c:channels[c]||c).join(' / ')}</small><small>{r.bytes!=null?bytes(r.bytes):'—'}</small>
   </div>)}
   {uid&&extra===undefined&&!error&&<small role="status"><LoadingRing/> {text('正在核对其他材质通道…','Checking additional material channels…')}</small>}
   {(!uid||extra===null||error)&&<small>{error?text('补查失败，仅列出已加载贴图','Lookup failed. Showing loaded textures only.'):text('仅列出已加载贴图','Loaded textures only')}</small>}
   {rows.length>0&&<div className="preview-stats-cost">
    <span>{text('贴图文件','Texture files')} <b>{files.length?partial(files.length)+bytes(files.reduce((n,t)=>n+t.bytes!,0)):'—'}</b></span>
    <span>{text('估算显存','Estimated VRAM')} <b>{known.length?partial(known.length)+bytes(known.reduce((n,t)=>n+t.width!*t.height!*4,0)):'—'}</b></span>
    <small>{text('按 RGBA8 基础层估算，同一文件只计一次。','RGBA8 base level, counted once per file.')}</small>
   </div>}
   <details><summary>{text('高负载提醒','Warning thresholds')}</summary>
    {threshold.map((value,i)=><label key={i}>{i?text('贴图长边（像素）','Longest side (px)'):text('三角面数','Triangles')}
     <input type="number" min="0" step="1" value={value} onChange={e=>{
      const n=Number(e.target.value);
      if(!Number.isSafeInteger(n)||n<0)return;
      const next=threshold.slice();next[i]=n;setThreshold(next);
      try{savePreference(prefs,JSON.stringify(next));}catch{/* Session only. */}
     }}/></label>)}
    <small>{text('超过设定值时标色，填 0 关闭该项。','Highlight above these values. Set 0 to disable.')}</small>
   </details>
  </div>
 </>;
}
