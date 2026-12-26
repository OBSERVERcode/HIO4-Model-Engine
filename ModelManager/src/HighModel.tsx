import {useEffect,useRef,useState} from 'react';
import * as THREE from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OBJLoader} from 'three/addons/loaders/OBJLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {Box20Regular} from '@fluentui/react-icons';
import ArtworkPanel,{type ArtKind} from './ArtworkPanel';
import {iconSizes,type ArtworkProfile,type PreviewSource} from './Artwork';
import {disposeObject} from './AssetPreview';
import LoadingRing from './LoadingRing';
import {uiLanguage} from './i18n';

type Input={name:string;bytes:ArrayBuffer;assets?:[string,ArrayBuffer][]};
declare global {interface Window{highModel?:{
 path:(path:string,collection:string,lines:boolean)=>Promise<Input|null>;
 choose:(collection:string,lines:boolean)=>Promise<Input|null>;
 drop:(file:File,collection:string,lines:boolean)=>Promise<Input|null>;
 locate:(collection:string)=>Promise<Input|null>;
}}}
async function parseSource({bytes,name,assets}:Input,icon:boolean){
 if(name.toLowerCase().endsWith('.obj'))return new OBJLoader().parse(new TextDecoder().decode(bytes));
 const manager=new THREE.LoadingManager();
 const urls=new Map<string,string>();
 try{
   for(const [uri,part] of assets||[]){
     const type=/\.png$/i.test(uri)?'image/png':/\.jpe?g$/i.test(uri)?'image/jpeg':/\.webp$/i.test(uri)?'image/webp':'application/octet-stream';
     urls.set(uri,URL.createObjectURL(new Blob([part],{type})));
   }
   // Only buffers supplied by the desktop or embedded inside the file may be read.
   manager.setURLModifier(url=>{
     if(/^(blob:|data:)/i.test(url))return url;
     const local=urls.get(url);
     if(!local)throw Error('MISSING_COMPANION');
     return local;
   });
   const loader=new GLTFLoader(manager);
   if(!icon&&/\.gltf$/i.test(name))loader.register(parser=>({
     name:'GeometryOnly',
     beforeRoot(){
       for(const mesh of parser.json.meshes||[])for(const primitive of mesh.primitives)delete primitive.material;
       return Promise.resolve();
     }
   }));
   return (await loader.parseAsync(bytes,'')).scene;
 }finally{urls.forEach(url=>URL.revokeObjectURL(url));}
}
// The glTF loader expands triangle strips, including repeated-index connectors.
// Keep the winding of every real face, and never mutate shared source buffers.
function trimConnectors(geometry:THREE.BufferGeometry){
 const index=geometry.index;
 if(!index||geometry.groups.length||geometry.drawRange.count!==Infinity)return;
 const src=index.array;
 let dst:typeof src|undefined,w=0;
 for(let i=0;i<src.length;i+=3){
   const a=src[i],b=src[i+1],c=src[i+2];
   if(a===b||a===c||b===c){
     dst??=src.slice();
     continue;
   }
   if(dst){dst[w]=a;dst[w+1]=b;dst[w+2]=c;}
   w+=3;
 }
 if(dst)geometry.setIndex(new THREE.BufferAttribute(dst.subarray(0,w),1));
}
async function createSource(input:Input,icon:boolean){
 const {name}=input;
 const object=await parseSource(input,icon);
 const scene=new THREE.Scene();
 let renderer:THREE.WebGLRenderer|undefined,environment:THREE.WebGLRenderTarget|undefined;
 const dispose=()=>{
   disposeObject(object);
   environment?.dispose();
   renderer?.dispose();
   renderer?.forceContextLoss();
 };
 try{
   let triangles=0;
   object.traverse(node=>{
     if(node instanceof THREE.Light||node instanceof THREE.Line||node instanceof THREE.Points)node.visible=false;
     if(!(node instanceof THREE.Mesh))return;
     if(/\.gltf$/i.test(name))trimConnectors(node.geometry);
     triangles+=(node.geometry.index?.count??node.geometry.attributes.position.count)/3*(node instanceof THREE.InstancedMesh?node.count:1);
     for(const material of Array.isArray(node.material)?node.material:[node.material]){
       if(icon&&material instanceof THREE.MeshStandardMaterial){
         material.metalness=.16;material.roughness=.56;
       }
     }
   });
   if(!triangles)throw Error('EMPTY');
   renderer=new THREE.WebGLRenderer({alpha:true,antialias:true});
   scene.add(object);
   if(icon){
     const light=new THREE.DirectionalLight(0xffffff,3);
     light.position.set(-3,5,4);
     scene.add(light,new THREE.HemisphereLight(0xffffff,0x606060,3));
     const room=new RoomEnvironment(),generator=new THREE.PMREMGenerator(renderer);
     try{environment=generator.fromScene(room,.04);}
     finally{room.dispose();generator.dispose();}
     scene.environment=environment.texture;scene.environmentIntensity=1.1;
   }
   const source:PreviewSource={renderer,object,scene,camera:new THREE.PerspectiveCamera(),pdx:false};
   return {name,source,triangles,dispose};
 }catch(e){dispose();throw e;}
}
type Loaded=Awaited<ReturnType<typeof createSource>>;

export default function HighModel({kind,fixedWing,iconWidth,current,apply,pin}:ArtworkProfile&{current?:PreviewSource;pin?:(image:HTMLCanvasElement)=>Promise<void>;kind:ArtKind;apply:(image:string)=>void}){
 const en=uiLanguage()==='en',icon=kind==='icon';
 const [path,setPath]=useState('');
 const file=useRef<HTMLInputElement>(null);
 const [collection,setCollection]=useState('');
 const [model,show]=useState<Loaded>();
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 const [drag,setDrag]=useState(false),[needsBlender,requestBlender]=useState(false);
 const live=useRef(false);
 useEffect(()=>{
   live.current=true;
   return ()=>{live.current=false};
 },[]);
 useEffect(()=>()=>model?.dispose(),[model]);
 async function load(input:()=>Promise<Input|null>){
   if(busy)return;
   setBusy(true);setError('');
   try{
     const selected=await input();
     if(!selected||!live.current)return;
     requestBlender(false);
     const result=await createSource(selected,icon);
     if(live.current){show(result);setPath('');}else result.dispose();
   }catch(e){
     const message=String(e);
     requestBlender(message.includes('BLENDER_REQUIRED'));
     setError(message.includes('COLLECTION_NOT_FOUND')?(en?'No meshes in this collection.':'集合不存在或没有可用网格。'):
       message.includes('BLENDER_REQUIRED')?(en?'Blender not found. Locate it or choose glTF instead.':'未找到 Blender。可手动定位，或直接选择同目录的 .gltf 文件。'):
       message.includes('MISSING_COMPANION')?(en?'Missing glTF files. Keep the textures and buffers beside the model and use the desktop app.':'缺少 glTF 配套文件。请保留 textures 文件夹和外置网格，用桌面版打开。'):
       message.includes('INVALID_COMPANION')?(en?'Unsupported or non-local glTF reference.':'glTF 引用了模型目录外的文件或不支持的资源。'):
       message.includes('CHOOSE_ONE')?(en?'Drop a single supported model file.':'请直接拖入一个支持的模型文件。'):
       message.includes('UNSUPPORTED')?(en?'Unsupported model format.':'不支持该格式。请从下方列出的格式中选择。'):
       message.includes('TOO_LARGE')?(en?'Model and resources exceed 512 MiB.':'模型和配套资源合计超过 512 MiB。'):
       message.includes('BLENDER')?(en?'Blender export failed. Check the file and Blender installation.':'Blender 转换失败，请检查文件和 Blender 安装。'):
       (en?'Could not read the model. Try a self-contained GLB.':'无法读取模型，请检查网格或改用内嵌资源的 GLB。'));
   }finally{if(live.current)setBusy(false);}
 }
 function openFile(f:File){
   void load(async()=>{
     if(window.highModel)return window.highModel.drop(f,collection,!icon);
     if(!/\.(obj|glb|gltf)$/i.test(f.name))throw Error('UNSUPPORTED');
     if(f.size>512*1024*1024)throw Error('TOO_LARGE');
     return {name:f.name,bytes:await f.arrayBuffer()};
   });
 }
 const size=icon?iconSizes.find(s=>s.width===iconWidth)!:{width:508,height:248};
 const dimensions=size.width+' × '+size.height;
 const active=model?.source||current;
 function loadPath(){
   const value=path.trim().replace(/^"|"$/g,'');
   if(value&&window.highModel)void load(()=>window.highModel!.path(value,collection,!icon));
 }
 return <div className="high-render"
  data-dragging={drag||undefined}
  onDragOver={e=>{
    if(!e.dataTransfer.types.includes('Files'))return;
    e.preventDefault();e.stopPropagation();e.dataTransfer.dropEffect=busy?'none':'copy';setDrag(!busy);
  }}
  onDragLeave={e=>{if(!(e.relatedTarget instanceof Node&&e.currentTarget.contains(e.relatedTarget)))setDrag(false);}}
  onDrop={e=>{
    e.preventDefault();e.stopPropagation();setDrag(false);
    if(busy)return;
    if(e.dataTransfer.files.length!==1){setError(en?'Drop one model at a time.':'一次请拖入一个模型或文件夹。');return;}
    openFile(e.dataTransfer.files[0]);
  }}>
  <div className="high-source">
   {window.highModel&&<input className="high-path" data-high-path disabled={busy} value={path}
      placeholder={en?'Drop a model or enter a path':'拖入模型或输入文件路径'} onChange={e=>setPath(e.target.value)}
      onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();loadPath()}}}/>}
   {path.trim()&&<button disabled={busy} data-load-path onClick={loadPath}>{en?'Load':'读取'}</button>}
   <button data-high-pick disabled={busy} onClick={()=>window.highModel?void load(()=>window.highModel!.choose(collection,!icon)):file.current?.click()}>
    <Box20Regular/>{model?(en?'Change file':'更换文件'):(en?'Choose file':'选择文件')}
   </button>
   <input hidden ref={file} type="file" accept=".obj,.glb,.gltf" onChange={e=>{
     const f=e.target.files?.[0];e.target.value='';
     if(f)openFile(f);
   }}/>
   {window.highModel&&<label>Blender {en?'collection':'集合'}<input disabled={busy} data-high-collection maxLength={255} value={collection} onChange={e=>setCollection(e.target.value)} placeholder={en?'Optional · visible by default':'可选，留空使用可见对象'}/></label>}
  </div>
  {error&&<div role="alert">{error}</div>}
  {needsBlender&&!busy&&<button data-high-locate onClick={()=>void load(()=>window.highModel!.locate(collection))}>{en?'Locate blender.exe and retry':'定位 blender.exe 并重试'}</button>}
  <small>{pin?(en?'Saves the current project. Export Mod includes ':'保存当前项目，导出 Mod 时写入 ')+dimensions+(icon?(en?' · Model icon':' · 当前型号图标'):(en?' · Shared designer image, transparent white lines':' · 同一设计器窗口共用透明白线主图')):en?'Temporary preview only. Save the image before closing. The source is never added to your project.':'高模不入库。设计器仅临时预览，保留图片请在关闭前另存。'}</small>
  {busy?<div className="high-empty"><LoadingRing/>{en?'Reading high-poly source…':'正在读取高模…'}</div>:active?
    <>{model?<div className="high-meta" data-high-triangles={model.triangles}>{model.name} · {model.triangles.toLocaleString()} {en?'triangles':'三角面'}</div>
    :<small>{en?'Current model':'当前模型'}</small>}
    <ArtworkPanel source={active} fixedWing={fixedWing} iconWidth={iconWidth} name={(model?.name||"model").replace(/\.[^.]+$/,'')} warning="" external={{kind,apply,pin:pin?async image=>{
      setError('');setBusy(true);
      try{await pin(image);}catch(e){setError(String(e));}finally{if(live.current)setBusy(false);}
    }:undefined}}/></>:
    <div className="high-empty"><Box20Regular/><strong>{en?'Drop a model here':'拖入高模文件'} · glTF · GLB · OBJ{window.highModel?' · BLEND':''}</strong>
      <span>{window.highModel?(en?'Drop a folder or choose its .gltf file. Keep the textures folder beside it.':'可直接拖入整个文件夹，或选择 .gltf 文件。请保留同级 textures 文件夹。'):(en?'Use embedded textures. OBJ reads geometry only.':'网页版请使用内嵌资源，OBJ 仅读取几何。')}</span>
      {window.highModel&&<span>{en?'BLEND requires installed Blender. Select only trusted files.':'BLEND 需要本机 Blender，请只选可信文件。'}</span>}
    </div>}
 </div>;
}
