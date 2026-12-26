import * as THREE from 'three';

export function previewLight(scene:THREE.Scene,pdx=true,side=-1){
 const light=new THREE.DirectionalLight(0xffffff,pdx?3.6:3);
 if(pdx)light.position.set(-2,6,3);
 else light.position.set(3*side,5,4);
 scene.add(light,new THREE.HemisphereLight(0xffffff,0x606060,pdx?1.8:3));
 return light;
}

// Static PDX previews orbit the camera. One shadow pass covers the whole model,
// including the links beneath the hull, without material- or texture-specific tints.
export function setupPdxShadows(renderer:THREE.WebGLRenderer,scene:THREE.Scene,
 light:THREE.DirectionalLight,object:THREE.Object3D,center:THREE.Vector3,diagonal:number){
 const radius=diagonal*.52;
 renderer.shadowMap.enabled=true;
 renderer.shadowMap.type=THREE.PCFShadowMap;
 light.position.normalize().multiplyScalar(diagonal).add(center);
 light.target.position.copy(center);
 scene.add(light.target);
 light.castShadow=true;
 const shadow=light.shadow;
 shadow.mapSize.setScalar(1024);
 Object.assign(shadow.camera,{left:-radius,right:radius,top:radius,bottom:-radius,
  near:diagonal-radius,far:diagonal+radius});
 shadow.camera.updateProjectionMatrix();
 shadow.bias=-.0002;
 shadow.normalBias=diagonal/1024;
 shadow.radius=2;
 shadow.autoUpdate=false;
 shadow.needsUpdate=true;
 object.traverse(child=>{
  if((child as THREE.Mesh).isMesh)child.castShadow=child.receiveShadow=true;
 });
}
