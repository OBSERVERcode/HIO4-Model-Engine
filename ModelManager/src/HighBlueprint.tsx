import {useEffect,useRef,useState} from 'react';

// The vanilla designer's equipment image is a 508 × 248 transparent layer.
// Store only coverage. The selected background is never baked into a blueprint.
const width=508,height=248;
export async function blueprintAlpha(source:HTMLCanvasElement){
 const canvas=document.createElement('canvas');
 canvas.width=width;canvas.height=height;
 const ctx=canvas.getContext('2d')!;
 const scale=Math.min(width/source.width,height/source.height);
 const w=source.width*scale,h=source.height*scale;
 ctx.imageSmoothingQuality='high';
 ctx.drawImage(source,(width-w)/2,(height-h)/2,w,h);
 const rgba=ctx.getImageData(0,0,width,height).data;
 const alpha=new Uint8Array(width*height);
 for(let i=0;i<alpha.length;i++)alpha[i]=rgba[4*i+3];
 if(!alpha.some(Boolean))throw Error('蓝图没有可见线条');
 const stream=new Blob([alpha]).stream().pipeThrough(new CompressionStream('deflate'));
 const bytes=new Uint8Array(await new Response(stream).arrayBuffer());
 let raw='';
 for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));
 return btoa(raw);
}

export function HighBlueprint({alpha,label}:{alpha:string;label:string}){
 const ref=useRef<HTMLCanvasElement>(null);
 const [error,setError]=useState(false);
 useEffect(()=>{
   let live=true;
   setError(false);
   async function paint(){
     if(!alpha||alpha.length>170000)throw Error();
     const data=Uint8Array.from(atob(alpha),c=>c.charCodeAt(0));
     const stream=new Blob([data]).stream().pipeThrough(new DecompressionStream('deflate'));
     const reader=stream.getReader();
     const pixels=new ImageData(width,height);
     pixels.data.fill(255);
     let i=0;
     for(;;){
       const {value,done}=await reader.read();
       if(done)break;
       if(i+value.length>width*height){await reader.cancel();throw Error();}
       for(const a of value){pixels.data[4*i+3]=a;i++;}
     }
     if(i!==width*height)throw Error();
     if(live)ref.current?.getContext('2d')?.putImageData(pixels,0,0);
   }
   void paint().catch(()=>{if(live)setError(true);});
   return ()=>{live=false;};
 },[alpha]);
 return error?<small role="alert">{label} · ×</small>:<canvas data-high-blueprint data-model-contour aria-label={label} width={width} height={height} ref={ref}/>;
}
