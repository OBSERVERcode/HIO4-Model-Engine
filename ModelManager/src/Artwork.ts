import {contourMaterial,contours} from './Contour';
import {strokeIcon,type IconStroke} from './IconStroke';
import * as THREE from 'three';

export type PreviewSource={renderer:THREE.WebGLRenderer;scene:THREE.Scene;object:THREE.Object3D;camera:THREE.Camera;pdx:boolean};
export type View='angle'|'side'|'end'|'top'|'orbit';
export type Paper='clear'|'blue'|'ink';

// Largest observed vanilla sprites by pixel area, followed by common sizes.
// These are measured artwork dimensions, not renderer texture limits.
export const iconSizes=[
 {width:173,height:77,zh:'坦克',en:'Tank'},
 {width:144,height:61,zh:'固定翼',en:'Aircraft'},
 {width:146,height:54,zh:'通用 / 直升机',en:'General / helicopter'},
 {width:332,height:69,zh:'舰艇',en:'Ship'},
 {width:131,height:52,zh:'常用坦克',en:'Common tank'},
 {width:285,height:56,zh:'常用舰艇',en:'Common ship'},
] as const;
export type ArtworkProfile={fixedWing:boolean;iconWidth:typeof iconSizes[number]['width']};

function projection({object,camera,pdx}:PreviewSource,view:View,reverse:boolean,aspect:number){
 const bounds=new THREE.Box3().setFromObject(object,true);
 const size=bounds.getSize(new THREE.Vector3());
 const span=size.length();
 if(!(span>0&&Number.isFinite(span)))throw Error('geometry');
 const center=bounds.getCenter(new THREE.Vector3());
 // PDX uses the Z axis for length even if the wingspan exceeds it.
 const side=pdx||size.z>=size.x?new THREE.Vector3(-1,0,0):new THREE.Vector3(0,0,1);
 const y=new THREE.Vector3(0,1,0);
 const end=new THREE.Vector3().crossVectors(y,side);
 const back=view==='orbit'?camera.getWorldDirection(new THREE.Vector3()).negate():
  view==='top'?y.clone():view==='end'?end.clone():view==='side'?side.clone():
  side.clone().addScaledVector(end,.46).addScaledVector(y,.31).normalize();
 if(reverse)back.applyAxisAngle(y,Math.PI);
 const up=view==='top'?side.clone().multiplyScalar(reverse?1:-1):y;
 const right=new THREE.Vector3().crossVectors(up,back).normalize();
 up.crossVectors(back,right);
 // Fit only projected vertices. Using the eight world box corners wastes space on swept wings.
 const projected=new THREE.Box2(),xy=new THREE.Vector2(),v=new THREE.Vector3();
 const instance=new THREE.Matrix4();
 object.traverseVisible(node=>{
  if(!(node instanceof THREE.Mesh))return;
  const count=node.geometry.getAttribute('position')?.count||0;
  const instanced=node instanceof THREE.InstancedMesh;
  for(let n=0;n<(instanced?node.count:1);n++){
   if(instanced)node.getMatrixAt(n,instance);
   for(let i=0;i<count;i++){
    node.getVertexPosition(i,v);
    if(instanced)v.applyMatrix4(instance);
    v.applyMatrix4(node.matrixWorld).sub(center);
    projected.expandByPoint(xy.set(v.dot(right),v.dot(up)));
   }
  }
 });
 const middle=projected.getCenter(new THREE.Vector2());
 const dims=projected.getSize(xy);
 const h=Math.max(dims.y,dims.x/aspect)/.90;
 if(!(h>0&&Number.isFinite(h)))throw Error('empty');
 center.addScaledVector(right,middle.x).addScaledVector(up,middle.y);
 const ortho=new THREE.OrthographicCamera(-h*aspect/2,h*aspect/2,h/2,-h/2,span*.25,span*1.75);
 ortho.position.copy(center).addScaledVector(back,span);
 ortho.up.copy(up);
 ortho.lookAt(center);
 return ortho;
}

function canvas(w:number,h:number){
 const el=document.createElement('canvas');
 el.width=w;el.height=h;
 const ctx=el.getContext('2d',{willReadFrequently:true});
 if(!ctx)throw Error('canvas');
 return ctx;
}

// Integrate coverage before averaging colour so transparent texels cannot darken
// fine features. WebGL rows start at the bottom.
function nativeIcon(pixels:Uint8Array,width:number,height:number,scale:number,target?:HTMLCanvasElement){
 if(target){target.width=width;target.height=height;}
 const out=target?target.getContext('2d',{willReadFrequently:true})!:canvas(width,height);
 const image=out.createImageData(width,height),dst=image.data;
 const stride=width*scale*4;
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
  const start=((height-1-y)*stride+x*4)*scale;
  let r=0,g=0,b=0,a=0;
  for(let j=0;j<scale;j++){
   let p=start+j*stride;
   for(let i=0;i<scale;i++,p+=4){
    const alpha=pixels[p+3];
    a+=alpha;r+=pixels[p]*alpha;g+=pixels[p+1]*alpha;b+=pixels[p+2]*alpha;
   }
  }
  if(!a)continue;
  const p=(y*width+x)*4;
  dst[p]=r/a;dst[p+1]=g/a;dst[p+2]=b/a;dst[p+3]=a/(scale*scale);
 }
 // Mild local contrast on opaque surfaces only. Leave the silhouette intact.
 const src=dst.slice(),row=width*4;
 for(let y=1;y<height-1;y++)for(let x=1;x<width-1;x++){
  const p=y*row+4*x,a=p+3;
  if(Math.min(src[a],src[a-4],src[a+4],src[a-row],src[a+row])<250)continue;
  for(let i=p;i<p+3;i++){
   const mean=(src[i-4]+src[i+4]+src[i-row]+src[i+row])*.25;
   dst[i]=src[i]+Math.max(-12,Math.min(12,(src[i]-mean)*.55));
  }
 }
 out.putImageData(image,0,0);
 return out.canvas;
}

// Match the Pro DDS decoder and the active WebGL device. This is not a
// claim about the size that any particular game widget will display.
export function iconLimit(renderer:THREE.WebGLRenderer){
 const gl=renderer.getContext();
 return Math.min(4096,renderer.capabilities.maxTextureSize,gl.getParameter(gl.MAX_RENDERBUFFER_SIZE),gl.getParameter(gl.MAX_VIEWPORT_DIMS)[0]);
}

export function renderArtwork(source:PreviewSource,view:View,reverse:boolean,size:number|typeof iconSizes[number],blueprint:boolean,detail?:HTMLCanvasElement,stroke:IconStroke='off',maximum=false,quick=false){
 const {renderer,scene}=source;
 if(renderer.getContext().isContextLost())throw Error('WebGL');
 const native=typeof size!=='number';
 const limit=native?iconLimit(renderer):0;
 const width=native?(maximum?limit:size.width):size;
 const height=native?Math.round(size.height*width/size.width):width*17/36;
 // The largest common integer sampling grid for both 1x and 4x outputs.
 const scale=native?(maximum?1:quick?2:4*Math.floor(limit/(4*width))):blueprint?2:Math.max(2,1152/width);
 if(!scale)throw Error('Icon size exceeds device limits');
 const w=width*scale,h=height*scale;
 const camera=projection(source,view,reverse,w/h);
 function draw(edges:boolean){
  const original=renderer.getRenderTarget(),override=scene.overrideMaterial;
  const surface=edges?contourMaterial():null;
  const target=new THREE.WebGLRenderTarget(w,h,{colorSpace:edges?THREE.NoColorSpace:THREE.SRGBColorSpace});
  const pixels=new Uint8Array(w*h*4);
  try{
   scene.overrideMaterial=surface;
   renderer.setRenderTarget(target);
   renderer.render(scene,camera);
   renderer.readRenderTargetPixels(target,0,0,w,h,pixels);
  }finally{
   renderer.setRenderTarget(original);
   scene.overrideMaterial=override;
   target.dispose();surface?.dispose();
  }
  if(edges)contours(pixels,w,h,65535*(camera.top-camera.bottom)/h/(camera.far-camera.near));
  return pixels;
 }
 const pixels=draw(blueprint);
 if(!pixels.some((value,i)=>i%4===3&&value>0))throw Error('empty');
 if(!blueprint&&stroke!=='off'){
  strokeIcon(pixels,w,h,w/(native?size.width:144),stroke==='structure'?draw(true):undefined);
 }
 if(native){
  if(detail&&!maximum)nativeIcon(pixels,width*4,height*4,scale/4,detail);
  return nativeIcon(pixels,width,height,scale);
 }
 const large=canvas(w,h);
 large.putImageData(new ImageData(new Uint8ClampedArray(pixels.buffer),w,h),0,0);
 const out=canvas(width,height);
 out.imageSmoothingQuality='high';
 out.translate(0,height);
 out.scale(1,-1);
 out.drawImage(large.canvas,0,0,width,height);
 return out.canvas;
}

// Legacy uncompressed A8R8G8B8, top row first, straight alpha.
export function artworkDDS(image:HTMLCanvasElement){
 const {width,height}=image;
 const header=new Uint32Array(32);
 header.set([0x20534444,124,0x100f,height,width,width*4]);
 header.set([32,0x41,0,32,0xff0000,0xff00,0xff,0xff000000,0x1000],19);
 const {data}=image.getContext('2d')!.getImageData(0,0,width,height);
 for(let p=0;p<data.length;p+=4){
  const r=data[p];data[p]=data[p+2];data[p+2]=r;
 }
 return new Blob([header,data],{type:'image/vnd-ms.dds'});
}
