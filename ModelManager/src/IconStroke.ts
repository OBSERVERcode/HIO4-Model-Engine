export type IconStroke='off'|'outline'|'structure';

// Approximate Euclidean distance in third-pixel units. Work on the source
// samples, so a thin aerial never has to donate its fill to make an outline.
function distance(d:Uint8Array,w:number,h:number){
 for(let y=1;y<h-1;y++)for(let i=y*w+1,end=i+w-2;i<end;i++){
  if(d[i])d[i]=Math.min(d[i],d[i-1]+3,d[i-w]+3,d[i-w-1]+4,d[i-w+1]+4);
 }
 for(let y=h-2;y>0;y--)for(let i=(y+1)*w-2,end=i-w+2;i>end;i--){
  if(d[i])d[i]=Math.min(d[i],d[i+1]+3,d[i+w]+3,d[i+w-1]+4,d[i+w+1]+4);
 }
}

// Colour and depth are aligned, bottom-up WebGL readbacks. Only the colour
// pass owns opacity. No line may reveal hidden meshes or transparent decals.
export function strokeIcon(rgba:Uint8Array,w:number,h:number,samples:number,geometry?:Uint8Array){
 const d=new Uint8Array(w*h);
 for(let i=0;i<d.length;i++)d[i]=rgba[i*4+3]>=128?0:255;
 distance(d,w,h);
 const radius=.86*samples;
 for(let i=0;i<d.length;i++){
  if(!d[i]||d[i]===255)continue;
  const coverage=Math.min(1,radius+1-d[i]/3);
  if(coverage<=0)continue;
  const p=i*4,fill=rgba[p+3]/255;
  const ink=coverage*.96*(1-fill),alpha=fill+ink;
  for(let k=0;k<3;k++)rgba[p+k]=Math.round((rgba[p+k]*fill+(10+k)*ink)/alpha);
  rgba[p+3]=Math.round(alpha*255);
 }
 if(!geometry)return;
 // Strong depth/normal breaks only. Exclude the outer silhouette already
 // inked above, and don't feed the newly painted border back into the mask.
 for(let i=0;i<d.length;i++){
  const a=geometry[i*4+3];
  d[i]=!d[i]&&a>=220&&a<255?0:255;
 }
 distance(d,w,h);
 for(let i=0;i<d.length;i++){
  if(d[i]===255)continue;
  const p=i*4;
  if(!rgba[p+3])continue;
  const ink=.52*Math.min(1,Math.max(0,.18*samples+.5-d[i]/3));
  for(let k=0;k<3;k++)rgba[p+k]=Math.round(rgba[p+k]*(1-ink));
 }
}
