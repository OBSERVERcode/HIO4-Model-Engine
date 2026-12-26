import * as THREE from 'three';

// Orthographic depth is linear. Pack two normal channels and 16-bit depth
// into RGBA8 in the same depth-tested pass. Zero depth is reserved for air.
export function contourMaterial(){
 const mat=new THREE.MeshNormalMaterial({flatShading:true,side:THREE.DoubleSide});
 mat.onBeforeCompile=shader=>{
  shader.fragmentShader=shader.fragmentShader.replace(/}\s*$/, `
    float z = floor(gl_FragCoord.z * 65535.0 + 0.5);
    gl_FragColor = vec4(normalize(normal).xy * 0.5 + 0.5, floor(z / 256.0) / 255.0, mod(z, 256.0) / 255.0);
   }`);
 };
 return mat;
}

export function contours(raw:Uint8Array,w:number,h:number,zPerPixel:number){
 const edges=new Uint8Array(w*h);
 const steps=[-1,1,-w,w];
 for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){
  const i=y*w+x,p=i*4;
  const depth=raw[p+2]*256+raw[p+3];
  if(!depth)continue;
  let a=0;
  for(const step of steps){
   const q=p+step*4;
   const next=raw[q+2]*256+raw[q+3];
   if(!next){a=255;break;}
   // Cancel the local slope. Uniformly inclined surfaces produce no lines.
   const r=p-step*4,prev=raw[r+2]*256+raw[r+3];
   const bend=Math.abs(next+prev-2*depth)/zPerPixel;
   const dx=raw[p]-raw[q],dy=raw[p+1]-raw[q+1];
   const crease=dx*dx+dy*dy;
   if(bend>2.5||crease>7700)a=Math.max(a,226);
   else if(crease>2100)a=Math.max(a,Math.min(192,75+crease*.025));
  }
  edges[i]=a;
 }
 for(let i=w;i<edges.length-w;i++){
  const neighbor=Math.max(edges[i-1],edges[i+1],edges[i-w],edges[i+w]);
  raw[i*4]=raw[i*4+1]=raw[i*4+2]=255;
  raw[i*4+3]=Math.max(edges[i],neighbor*(neighbor===255 ? .85 : .45));
 }
}
