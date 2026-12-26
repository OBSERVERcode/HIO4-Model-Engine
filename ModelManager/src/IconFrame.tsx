import {useLayoutEffect,useRef,type ReactNode} from 'react';
import './iconFrame.css';
import {visibleBounds} from './IconBounds';

// One vanilla tank frame for all previews. The file retains its own dimensions.
const width=173,height=77,fill=.94;
export function fitIcon(image:HTMLImageElement|HTMLCanvasElement){
 const w=image instanceof HTMLImageElement?image.naturalWidth:image.width;
 const h=image instanceof HTMLImageElement?image.naturalHeight:image.height;
 if(!w||!h)return;
 image.style.transform='scale('+fill+')';
 // Keep the scratch buffer bounded even for high-resolution artwork.
 const sample=Math.min(1,1024/Math.max(w,h));
 const canvas=document.createElement('canvas');
 const sw=canvas.width=Math.max(1,Math.round(w*sample));
 const sh=canvas.height=Math.max(1,Math.round(h*sample));
 const ctx=canvas.getContext('2d');
 if(!ctx)return;
 let pixels:Uint8ClampedArray;
 try{
   ctx.drawImage(image,0,0,sw,sh);
   pixels=ctx.getImageData(0,0,sw,sh).data;
 }catch{return;}
 const bounds=visibleBounds(pixels,sw,sh);
 if(!bounds)return;
 const {left,right,top,bottom}=bounds;
 const inkW=(right-left+1)*w/sw,inkH=(bottom-top+1)*h/sh;
 const scale=fill*Math.min(width/inkW,height/inkH);
 const dx=(sw-left-right-1)*w/sw/2*scale/width;
 const dy=(sh-top-bottom-1)*h/sh/2*scale/height;
 // Relative to the full frame, so resizes need no observer or second readback.
 image.style.transform='translate('+dx*100+'%,'+dy*100+'%) scale('+scale/Math.min(width/w,height/h)+')';
}

type Props={auto?:string;children?:ReactNode;className?:string;flag?:string;canvas?:HTMLCanvasElement};
export default function IconFrame({children,className='',auto,flag,canvas}:Props){
 const ref=useRef<HTMLSpanElement>(null);
 useLayoutEffect(()=>{
   if(!canvas||!ref.current)return;
   ref.current.appendChild(canvas);
   fitIcon(canvas);
   return ()=>{canvas.remove();canvas.style.removeProperty('transform')};
 },[canvas]);
 return <span className={'equipment-icon '+className} ref={ref} data-auto-icon={auto} style={{aspectRatio:width+'/'+height}}
   onLoadCapture={e=>{if(e.target instanceof HTMLImageElement)fitIcon(e.target)}}>
   {children}
   {flag&&<span aria-hidden="true" data-flag-layer style={{backgroundImage:'url('+JSON.stringify(flag)+')'}}/>}
 </span>;
}
