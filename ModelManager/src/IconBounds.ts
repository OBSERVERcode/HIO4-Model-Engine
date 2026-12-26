export function visibleBounds(data:Uint8ClampedArray,width:number,height:number){
 let left=width,right=-1,top=height,bottom=-1;
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
  if(!data[(y*width+x)*4+3])continue;
  left=Math.min(x,left);right=Math.max(x,right);top=Math.min(y,top);bottom=Math.max(y,bottom);
 }
 return right<0?undefined:{left,right,top,bottom};
}

// The centered icon_selection_container is 154 × 56 for tanks and planes,
// 314 × 58 for ships. Keep the original DDS canvas and clear the frame edges.
export function gameIconBox(width:number,height:number){
 const ship=width===332||width===285;
 const w=Math.min(width-4,ship?304:144);
 const h=Math.min(height-4,ship?50:48);
 return {x:Math.round((width-w)/2),y:Math.round((height-h)/2),w,h};
}

export function fitGameIcon(canvas:HTMLCanvasElement,bounds:NonNullable<ReturnType<typeof visibleBounds>>){
 const {width,height}=canvas;
 const {left,right,top,bottom}=bounds;
 const sw=right-left+1,sh=bottom-top+1;
 const box=gameIconBox(width,height);
 const scale=Math.min(1,box.w/sw,box.h/sh);
 if(scale===1&&left>=box.x&&top>=box.y&&right<box.x+box.w&&bottom<box.y+box.h)return canvas;
 const result=document.createElement('canvas');
 result.width=width;result.height=height;
 const ctx=result.getContext('2d')!;
 ctx.imageSmoothingQuality='high';
 const w=Math.max(1,Math.round(sw*scale)),h=Math.max(1,Math.round(sh*scale));
 ctx.drawImage(canvas,left,top,sw,sh,Math.round((width-w)/2),Math.round((height-h)/2),w,h);
 return result;
}
