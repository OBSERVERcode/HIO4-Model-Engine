import * as THREE from 'three';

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
