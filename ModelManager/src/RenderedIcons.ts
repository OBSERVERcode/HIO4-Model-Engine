import * as THREE from 'three';
import {flagYearsEnabled} from './FlagYearSettings';
import {drawFlag,sourceFlag} from './ModelIcons';
import type {Row,State} from './api';
import {artworkDDS,iconSizes,renderArtwork,type ArtworkProfile,type PreviewSource} from './Artwork';
import {previewLight,setupPdxShadows} from './PdxLighting';
import {loadPdxPreview} from './PdxPreview';
import {blueprintAlpha} from './HighBlueprint';
import {fitGameIcon,visibleBounds} from './IconBounds';

export function renderIcon(source:PreviewSource,width:number,quick=false){
 const size=iconSizes.find(s=>s.width===width)!;
 return renderArtwork(source,'side',false,size,false,undefined,'structure',false,quick);
}

// The saved high-poly image is a portable, native-size PNG. No source paths or meshes.
export function nativeIconCanvas(source:HTMLCanvasElement|HTMLImageElement,width:number){
 const size=iconSizes.find(s=>s.width===width)!;
 const output=document.createElement('canvas');
 output.width=width;output.height=size.height;
 const ctx=output.getContext('2d')!;
 const scale=Math.min(width/source.width,size.height/source.height);
 const w=source.width*scale,h=source.height*scale;
 ctx.imageSmoothingQuality='high';
 ctx.drawImage(source,(width-w)/2,(size.height-h)/2,w,h);
 return output;
}

async function encodeIcon(image:HTMLCanvasElement){
 const compressed=artworkDDS(image).stream().pipeThrough(new CompressionStream('deflate'));
 const bytes=new Uint8Array(await new Response(compressed).arrayBuffer());
 let raw='';
 for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));
 return btoa(raw);
}

type Progress=(done:number,pinned:number,failed:string[],reused:number)=>void;

export async function renderBatch(state:State,project:string,jobs:string[],signal:AbortSignal,progress:Progress,
                                  mode:'import'|'export',options:{importKey?:string;flags?:boolean;renderAll?:boolean}={}){
 const models=new Map(state.models.map(m=>[m.model_uid,m]));
 const images:Record<string,string>=Object.create(null);
 const failed:string[]=[];
 let renderer:THREE.WebGLRenderer|undefined,pinned=0,reused=0,done=0;
 const exporting=mode==='export';
 const byYear=flagYearsEnabled();
 try{
  for(const uid of jobs){
   signal.throwIfAborted();
   progress(done,pinned,failed,reused);
   const model=models.get(uid);
   const width=artworkProfile(state,model).iconWidth;
   const saved=exporting&&(model?.high_icon_png||(!options.renderAll&&model?.side_icon_png));
   try{
    let canvas:HTMLCanvasElement;
    if(saved){
     if(!/^data:image\/png;base64,[a-zA-Z0-9+/=]+$/.test(saved))throw Error('图标格式无效 · '+uid);
     const image=new Image();
     image.src=saved;
     await image.decode();
     canvas=nativeIconCanvas(image,width);
    }else{
     const {object}=await loadPdxPreview(uid,signal,project,undefined,options.importKey);
     const scene=new THREE.Scene(),light=previewLight(scene);
     try{
      renderer??=new THREE.WebGLRenderer({alpha:true,antialias:true});
      scene.add(object);
      const box=new THREE.Box3().setFromObject(object,true);
      setupPdxShadows(renderer,scene,light,object,box.getCenter(new THREE.Vector3()),box.getSize(new THREE.Vector3()).length()||1);
      canvas=renderIcon({renderer,scene,object,camera:new THREE.PerspectiveCamera(),pdx:true},width);
     }finally{disposeObject(object);light.shadow.dispose();renderer?.renderLists.dispose();}
    }
    const {width:w,height:h}=canvas;
    const bounds=visibleBounds(canvas.getContext('2d')!.getImageData(0,0,w,h).data,w,h);
    if(!bounds)throw Error('图标为空');
    if(exporting){
     canvas=fitGameIcon(canvas,bounds);
     images[uid]=await encodeIcon(options.flags?await drawFlag(canvas,sourceFlag(state,model,byYear)):canvas);
     if(saved&&model?.high_icon_png)pinned++;
     else if(saved)reused++;
    }else images[uid]=canvas.toDataURL();
   }catch(e){
    signal.throwIfAborted();
    if(saved)throw Error((model?.name_zh||uid)+' · '+String(e));
    failed.push((model?.name_zh||model?.name_en||uid)+' · '+String(e));
   }
   done++;
  }
  signal.throwIfAborted();
  progress(done,pinned,failed,reused);
  return {images,failed};
 }finally{renderer?.dispose();renderer?.forceContextLoss();}
}

export async function prepareIcons(state:State,project:string,jobs:string[],signal:AbortSignal,progress:Progress,flags:boolean,renderAll=false){
 return (await renderBatch(state,project,jobs,signal,progress,'export',{flags,renderAll})).images;
}

export type BlueprintJob={key:string;uid:string;role:string};
export async function prepareBlueprints(state:State,project:string,jobs:BlueprintJob[],signal:AbortSignal,progress:(done:number)=>void){
 const models=new Map(state.models.map(m=>[m.model_uid,m]));
 const images:Record<string,string>={};
 const rendered=new Map<string,string>();
 let renderer:THREE.WebGLRenderer|undefined;
 try{
  for(const [index,{key,uid,role}] of jobs.entries()){
   signal.throwIfAborted();
   const model=models.get(uid);
   const view=artworkProfile(state,model,role).fixedWing?'top':'side';
   const cacheKey=uid+'/'+view;
   let alpha=rendered.get(cacheKey);
   if(!alpha){
    try{
     const {object}=await loadPdxPreview(uid,signal,project);
     try{
      renderer??=new THREE.WebGLRenderer({alpha:true,antialias:true});
      const scene=new THREE.Scene();
      scene.add(object);
      const canvas=renderArtwork({renderer,scene,object,camera:new THREE.PerspectiveCamera(),pdx:true},view,false,1152,true);
      alpha=await blueprintAlpha(canvas);
      rendered.set(cacheKey,alpha);
     }finally{disposeObject(object);renderer?.renderLists.dispose();}
    }catch(e){
     signal.throwIfAborted();
     throw Error('蓝图渲染失败 · '+key+' · '+(model?.name_zh||uid)+' · '+String(e));
    }
   }
   images[key]=alpha;
   progress(index+1);
  }
  signal.throwIfAborted();
  return images;
 }finally{renderer?.dispose();renderer?.forceContextLoss();}
}

export function artworkProfile(state:State,model?:Row,roleHint?:string):ArtworkProfile{
 const family=state.families.find(f=>f.family_uid===model?.family_uid);
 const major=model?.reality_major||family?.reality_major||model?.major_class||family?.major_class;
 const hint=[model?.reality_role,model?.equipment_bindings?.[0]?.route,roleHint].join(' ');
 const fixedWing=major?major==='A':!/helicopter/i.test(hint)&&/airframe|fighter|bomber/i.test(hint);
 const sea=major?major==='S':/ship_hull|destroyer|battleship|submarine/i.test(hint);
 const tank=major?major==='T':/tank|mbt|spg|armor_chassis/i.test(hint);
 return {fixedWing,iconWidth:sea?332:tank?173:fixedWing?144:146};
}

export function disposeObject(object:THREE.Object3D){object.traverse(child=>{const mesh=child as THREE.Mesh;mesh.geometry?.dispose();const materials=Array.isArray(mesh.material)?mesh.material:[mesh.material];materials.filter(Boolean).forEach(m=>{for(const value of Object.values(m))if(value instanceof THREE.Texture)value.dispose();m.dispose();});});}

