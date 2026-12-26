import {createRoot} from 'react-dom/client';
import {flushSync} from 'react-dom';
import {fitIcon} from './IconFrame';
import {GalleryCard,GroupTitle,type Card,type Languages,type GalleryGroup} from './GalleryCards';
import {galleryPng} from './GalleryPng';
import {translate} from './i18n';
import type {Row} from './api';

// Only embed decoded project images. No paths, network references or HTML input
// from the project are interpolated into the SVG.
async function embedded(src:string,limit:number){
 const image=new Image();
 image.src=src;
 await image.decode();
 if(src.startsWith('data:image/png;base64,')&&image.naturalWidth<=limit)return src;
 const ratio=Math.min(1,limit/Math.max(image.naturalWidth,image.naturalHeight));
 const canvas=document.createElement('canvas');
 canvas.width=Math.max(1,Math.round(image.naturalWidth*ratio));
 canvas.height=Math.max(1,Math.round(image.naturalHeight*ratio));
 canvas.getContext('2d')!.drawImage(image,0,0,canvas.width,canvas.height);
 return canvas.toDataURL();
}

const styles=('display position top left right bottom box-sizing width height min-width max-width min-height max-height '+
 'flex flex-direction align-items justify-content align-self gap grid-template-columns grid-template-rows '+
 'padding margin border border-radius background-color background-image background-size box-shadow '+
 'font-family font-size line-height font-weight color text-align white-space overflow-wrap vertical-align '+
 'overflow text-overflow object-fit transform transform-origin opacity fill stroke letter-spacing').split(' ');

async function rasterize(node:HTMLElement,width:number){
 await Promise.all(Array.from(node.querySelectorAll('img'),async img=>{
   await img.decode();
   fitIcon(img);
 }));
 const height=Math.ceil(node.getBoundingClientRect().height);
 const copy=node.cloneNode(true) as HTMLElement;
 const elements=[node,...node.querySelectorAll('*')];
 const clones=[copy,...copy.querySelectorAll<HTMLElement|SVGElement>('*')];
 for(const [i,target] of clones.entries()){
   const css=getComputedStyle(elements[i]);
   target.removeAttribute('style');
   for(const property of styles)target.style.setProperty(property,css.getPropertyValue(property));
   target.removeAttribute('title');
 }
 const xml=new XMLSerializer().serializeToString(copy);
 const svg='<svg xmlns="http://www.w3.org/2000/svg" width="'+width*2+'" height="'+height*2+'" viewBox="0 0 '+width+' '+height+'">'+
   '<foreignObject width="100%" height="100%">'+xml+'</foreignObject></svg>';
 const bitmap=new Image();
 bitmap.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg);
 await bitmap.decode();
 const canvas=document.createElement('canvas');
 canvas.width=width*2;
 canvas.height=height*2;
 const ctx=canvas.getContext('2d',{willReadFrequently:true})!;
 ctx.fillStyle=getComputedStyle(node).backgroundColor;
 ctx.fillRect(0,0,canvas.width,canvas.height);
 ctx.drawImage(bitmap,0,0);
 return ctx;
}

type Options={
 parent:HTMLElement;groups:GalleryGroup[];language:Languages;columns:number;
 card:(row:Row)=>Card;progress:(count:number)=>void;signal:AbortSignal;
};
export async function exportGallery({parent,groups,language,columns,card,progress,signal}:Options){
 const width=32+columns*204+(columns-1)*10;
 const png=galleryPng(width*2);
 const host=document.createElement('div');
 host.className='gallery-staging';
 host.inert=true;
 host.style.width=width+'px';
 parent.appendChild(host);
 const root=createRoot(host);
 const flags=new Map<string,Promise<string>>();
 let done=0,missing=0;
 try{
   await document.fonts.ready;
   for(const group of groups){
     const step=columns*4;
     for(let start=0;start<group.rows.length;start+=step){
       signal.throwIfAborted();
       const cards=await Promise.all(group.rows.slice(start,start+step).map(async row=>{
         const item=card(row);
         const src=item.src&&await embedded(item.src,1024).catch(()=>undefined);
         let flag;
         if(!src)missing++;
         else if(item.flag){
           if(!flags.has(item.flag))flags.set(item.flag,embedded(item.flag,180));
           flag=await flags.get(item.flag);
         }
         return {...item,src,flag};
       }));
       signal.throwIfAborted();
       flushSync(()=>root.render(<div className="gallery-sheet">
         {!start&&<div className="role-heading"><GroupTitle group={group} language={language}/></div>}
         <div className="model-tiles" style={{gridTemplateColumns:'repeat('+columns+',1fr)',
           paddingTop:start?0:4,paddingBottom:start+step<group.rows.length?10:16}}>
           {cards.map(item=><GalleryCard key={item.model.model_uid} card={item} language={language}>
             {item.src?<img alt="" src={item.src}/>:<span className="tile-missing">{translate('暂无图标',language==='en'?'en':'zh')}</span>}
           </GalleryCard>)}
         </div>
       </div>));
       const ctx=await rasterize(host.firstElementChild as HTMLElement,width);
       await png.append(ctx);
       done+=cards.length;
       progress(done);
       await new Promise(resolve=>setTimeout(resolve,0));
     }
   }
   signal.throwIfAborted();
   return {...await png.finish(),missing};
 }catch(error){
   await png.abort();
   throw error;
 }finally{
   root.unmount();
   host.remove();
 }
}
