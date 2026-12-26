import IconFrame from './IconFrame';
import {useEffect,useState} from 'react';
import {artworkDDS,iconLimit,iconSizes,renderArtwork,type ArtworkProfile,type Paper,type PreviewSource,type View} from './Artwork';
import type {IconStroke} from './IconStroke';
import {uiLanguage} from './i18n';
import './artwork.css';

type Mode='model'|'icon'|'blueprint';
export type ArtKind=Exclude<Mode,'model'>;
export default function ArtworkPanel({source,name,warning,fixedWing,iconWidth,external}:ArtworkProfile&{source:PreviewSource;name:string;warning:string;
 external?:{kind:ArtKind;pin?:(canvas:HTMLCanvasElement)=>void;apply:(image:string)=>void}}){
 const en=uiLanguage()==='en';
 const [mode,setMode]=useState<Mode>(external?.kind||'model');
 const [view,setView]=useState<View>(external?.kind==='blueprint'&&fixedWing?'top':'side');
 const [reverse,setReverse]=useState(false);
 const [iconSize,setIconSize]=useState('native-'+iconWidth);
 const [stroke,setStroke]=useState<IconStroke>('structure');
 const [resolution,setResolution]=useState('1');
 const [paper,setPaper]=useState<Paper>('blue');
 const [image,setImage]=useState<{output:HTMLCanvasElement;detail?:HTMLCanvasElement}>();
 const [error,setError]=useState(false);
 const blueprint=mode==='blueprint';
 const [lineWidth,setLineWidth]=useState(1152);
 const size=blueprint?lineWidth:iconSizes.find(s=>'native-'+s.width===iconSize)??Number(iconSize);
 const maximum=typeof size!=='number'&&resolution==='max';
 useEffect(()=>{
  setImage(undefined);setError(false);
  if(mode==='model')return;
  const frame=requestAnimationFrame(()=>{
   try{
    const detail=typeof size==='number'||maximum?undefined:document.createElement('canvas');
    setImage({output:renderArtwork(source,view,reverse,size,blueprint,detail,stroke,maximum),detail});
   }
   catch(e){console.error(e);setError(true);}
  });
  return ()=>cancelAnimationFrame(frame);
 },[mode,source,view,reverse,size,blueprint,stroke,maximum]);
 function change(next:Mode){
  if(mode===next)return;
  setMode(next);setView(next==='blueprint'&&fixedWing?'top':'side');setReverse(false);
 }
 return <>
  {!external&&<div className="art-modes" role="group" aria-label={en?'Render mode':'渲染方式'}>
   {(['model','icon','blueprint'] as const).map((id,i)=>
    <button key={id} type="button" data-art-mode={id} aria-pressed={mode===id} onClick={()=>change(id)}>
     {(en?['3D model','Icon','Contour blueprint']:['三维模型','图标','轮廓蓝图'])[i]}
    </button>)}
  </div>}
  {mode!=='model'&&<div className="art-workbench">
   <div className="art-tools">
    <select aria-label={en?'View':'视角'} value={view} onChange={e=>setView(e.target.value as View)}>
     {(['angle','side','end','top','orbit'] as const).filter(id=>!external||id!=='orbit').map((id,i)=>
      <option key={id} value={id}>{(en?['Angled','Side profile','End','Top','From 3D view']:['斜俯视','正侧面','端视','顶视图','沿用三维视角'])[i]}</option>)}
    </select>
    <button type="button" aria-pressed={reverse} onClick={()=>setReverse(!reverse)}>{en?'Rotate 180°':'转向 180°'}</button>
    {blueprint?<select aria-label={en?'Preview background':'预览背景'} value={paper} onChange={e=>setPaper(e.target.value as Paper)}>
     <option value="blue">{en?'Preview · Blue grid':'预览 · 蓝底白线'}</option>
     <option value="clear">{en?'Preview · Transparent':'预览 · 透明白线'}</option>
     <option value="ink">{en?'Preview · Black on paper':'预览 · 黑白线稿'}</option>
    </select>:<select aria-label={en?'Icon size':'图标尺寸'} value={iconSize} onChange={e=>{setIconSize(e.target.value);setResolution('1');}}>
     <optgroup label={en?'Vanilla sizes':'原版尺寸'}>
      {iconSizes.map(s=><option key={s.width} value={'native-'+s.width}>{en?s.en:s.zh} · {s.width} × {s.height}</option>)}
     </optgroup>
     <optgroup label={en?'Other sizes':'其他尺寸'}>
      {(external?[144,288,576,1152]:[144,288,576]).map(w=><option key={w} value={w}>{w} × {w*17/36}</option>)}
     </optgroup>
    </select>}
    {!blueprint&&<select aria-label={en?'Icon outline':'图标描边'} value={stroke} onChange={e=>setStroke(e.target.value as IconStroke)}>
     <option value="structure">{en?'Outline + creases':'轮廓与结构线'}</option>
     <option value="outline">{en?'Outline only':'仅外轮廓'}</option>
     <option value="off">{en?'No outline':'无描边'}</option>
    </select>}
    {typeof size!=='number'&&<select aria-label={en?'Output resolution':'输出分辨率'} value={resolution} onChange={e=>setResolution(e.target.value)}>
     <option value="1">{en?'Original 1×':'原尺寸 1×'}</option>
     <option value="4">{en?'High resolution 4×':'高清 4×'}</option>
     <option value="max">{en?'Pro maximum':'Pro 最大'} · {iconLimit(source.renderer)} px</option>
    </select>}
    {external&&blueprint&&<select aria-label={en?'Blueprint size':'蓝图尺寸'} value={lineWidth} onChange={e=>setLineWidth(Number(e.target.value))}>
      {[1152,2304].map(w=><option key={w} value={w}>{w} × {w*17/36}</option>)}
    </select>}
   </div>
   {image?<Output {...{name,view,reverse,mode,en}} {...image} highRes={typeof size!=='number'&&resolution!=='1'} apply={external?.apply} pin={external?.pin} paper={blueprint?paper:'clear'}/>:
    <div className="art-stage" role="status">{error?(en?'Render failed. Check the mesh and WebGL.':'出图失败，请检查网格与 WebGL。'):(en?'Rendering…':'正在渲染…')}</div>}
   {warning&&<div className="art-warning" role="alert">{warning}</div>}
  </div>}
 </>;
}

function Output({name,view,reverse,mode,output,detail,highRes,paper,en,apply,pin}:{pin?:(canvas:HTMLCanvasElement)=>void;name:string;view:View;reverse:boolean;mode:Mode;output:HTMLCanvasElement;detail?:HTMLCanvasElement;highRes:boolean;paper:Paper;en:boolean;apply?:(url:string)=>void}){
 const [zoom,setZoom]=useState(false);
 const file=highRes&&detail?detail:output;
 const base=name.replace(/[^a-zA-Z0-9_-]+/g,'_').replace(/^_+|_+$/g,'').slice(0,80)||'model';
 const stem=base+'-'+mode+'-'+view+(reverse?'-180':'')+(mode==='blueprint'?'-lines':'')+'-'+file.width+(detail||highRes?'x'+file.height:'');
 function save(blob:Blob,format:string){
  const url=URL.createObjectURL(blob);
  const a=document.createElement('a');
  a.href=url;a.download=stem+'.'+format;a.click();
  setTimeout(()=>URL.revokeObjectURL(url),30000);
 }
 return <>
  <div className={'art-stage '+paper}>
   {mode==='icon'?<div className="art-sheet" data-kind={mode}><IconFrame canvas={zoom&&detail?detail:file}/></div>:
    <div key="blueprint" className="art-sheet" data-kind={mode} ref={el=>{if(el)el.replaceChildren(file);}}/>}
  </div>
  <div className="art-tools">
   <span>{file.width} × {file.height} · {highRes?(en?'In-game scaling unverified':'游戏内缩放未验证'):mode==='blueprint'?(en?'Export: white lines on transparent':'仅保存透明底白线'):apply?(en?'Transparent':'透明底彩色图标'):(en?'Export only':'仅另存，不改绑定')}</span>
   {detail&&!highRes&&<button type="button" data-art-detail aria-pressed={zoom} onClick={()=>setZoom(!zoom)}>{zoom?(en?'Standard preview':'标准预览'):(en?'Inspect 4×':'查看细节 4×')}</button>}
   {apply&&<button type="button" data-high-apply onClick={()=>apply(file.toDataURL())}>{en?'Preview in designer':'在设计器预览'}</button>}
   <button type="button" data-art-save="dds" onClick={()=>save(artworkDDS(file),'dds')}>{en?'Save DDS':'另存 DDS'}</button>
   <button type="button" data-art-save="png" onClick={()=>file.toBlob(blob=>{if(blob)save(blob,'png');})}>{en?'Save PNG':'另存 PNG'}</button>
   {pin&&<button type="button" data-high-pin onClick={()=>pin(file)}>{mode==='blueprint'?(en?'Save Mod blueprint':'保存为 Mod 蓝图'):(en?'Save Mod icon':'保存为 Mod 图标')}</button>}
  </div>
 </>;
}

// Mounted only when the designer explicitly selects the live contour layer.
export function DesignerContour({source,fixedWing}:{source:PreviewSource;fixedWing:boolean}){
 const [url,setUrl]=useState('');
 const en=uiLanguage()==='en';
 useEffect(()=>{
  setUrl('');
  const frame=requestAnimationFrame(()=>{
   try{setUrl(renderArtwork(source,fixedWing?'top':'side',false,1152,true).toDataURL());}
   catch(e){console.error(e);setUrl('error');}
  });
  return ()=>cancelAnimationFrame(frame);
 },[source,fixedWing]);
 if(url==='error')return <small role="alert">{en?'Contour unavailable':'无法生成模型轮廓'}</small>;
 return url?<img data-model-contour src={url} alt={en?'Model contour':'模型轮廓'}/>:<small>{en?'Rendering…':'正在渲染…'}</small>;
}
