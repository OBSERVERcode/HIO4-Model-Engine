import {useFlagYears} from './FlagYearSettings';
import {sourceYear} from './flagYears';
import {countryInfo,unknownFlag} from './countries';
import type {Row,State} from './api';
import {gameIconBox} from './IconBounds';

export function useIconFlag(){
 const byYear=useFlagYears();
 return (state:State,model?:Row,tag?:string)=>state.project.icon_flags?sourceFlag(state,model,byYear,tag):undefined;
}

export function sourceFlag(state:State,model:Row|undefined,byYear:boolean,tag?:string){
 if(!model)return;
 if(!tag){
   const family=model.pending_family||state.families.find(f=>f.family_uid===model.family_uid);
   tag=state.countries.find(c=>c.country_uid===family?.country_uid)?.source_tag;
 }
 if(!tag||tag==='GEN'||tag==='all')return;
 const url=countryInfo(tag,state.project,byYear?sourceYear(state,model):undefined).image;
 // Only use bundled or embedded flags. Never load an external image into the export canvas.
 if(!url||url===unknownFlag)return;
 if(url.startsWith('data:image/'))return url;
 try{
   const asset=new URL(url,location.href);
   if(asset.origin===location.origin&&/^\/(assets|src|node_modules)\//.test(asset.pathname))return asset.href;
 }catch{/* Ignore invalid project flag paths. */}
}

async function decode(src:string){
 const img=new Image();
 img.src=src;
 await img.decode();
 return img;
}

export function flagSize(width:number,height:number){
 const w=Math.round(Math.min(width*.145,height*.38));
 return {w,h:Math.round(w*.64)};
}

// Only final DDS output is composited. Never modify a model's PNG.
export async function drawFlag(canvas:HTMLCanvasElement,url?:string){
 if(!url)return canvas;
 const flag=await decode(url);
 const ctx=canvas.getContext('2d')!;
 const box=gameIconBox(canvas.width,canvas.height);
 const {w,h}=flagSize(box.w,box.h);
 // Keep both sides of the 1 px border inside the game's visible icon area.
 const x=box.x;
 ctx.fillStyle='#17191a';
 ctx.fillRect(x,box.y,w+2,h+2);
 ctx.imageSmoothingQuality='high';
 ctx.drawImage(flag,x+1,box.y+1,w,h);
 return canvas;
}
