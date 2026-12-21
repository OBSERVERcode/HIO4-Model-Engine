import {ProjectActive} from './api';
import {useContext} from 'react';
import {useProjectId} from './api';
import {localizeMessage,t,uiName,uiLanguage} from './i18n';
import {useEffect,useRef,useState} from 'react';
import {type Row,type State} from './api';
import * as THREE from 'three';
import {setupPdxShadows} from './PdxLighting';
import {loadPdxPreview} from './PdxPreview';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {OBJLoader} from 'three/addons/loaders/OBJLoader.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {TGALoader} from 'three/addons/loaders/TGALoader.js';
export default function AssetPreview({state,model,resourceUid,label,countryCard,draft}:{draft?:Row;countryCard?:Row;label?:{display:string;display_en?:string;standard:string;pool_name:boolean};state:State;model?:Row;resourceUid?:string}){
 const projectId=useProjectId();
 const active=useContext(ProjectActive);
 const appearance=state.appearances.find(a=>a.appearance_uid===model?.appearance_uid);
 const localName=countryCard?.key||countryCard?.[uiLanguage()];
 const linkedIcon=countryCard?.icon?state.icons.find(i=>i.icon_uid===countryCard.icon):state.icons.find(i=>i.model_uid===model?.model_uid&&i.enabled!==false)||state.icons.find(i=>!i.model_uid&&i.family_uid===model?.family_uid&&i.enabled!==false);
 const icon=countryCard?.icon==='原版'?undefined:state.resources.find(r=>r.resource_uid===(linkedIcon?.resource_uid||appearance?.icon_resource_uid));
 const selected=state.resources.find(r=>r.resource_uid===(resourceUid||appearance?.preview_resource_uid));
 const offline=!draft&&!model?.source_inventory&&state.project.utt_assignment_version===2&&!state.sources.some(s=>s.name?.includes('3413890094')&&s.root_path&&s.root_path!=='@utt');
 const [iconError,setIconError]=useState('');
 const host=useRef<HTMLDivElement>(null);const[message,setMessage]=useState('');
 const ext=selected?.relative_path.split('.').pop()?.toLowerCase();
 const pdx=!!model&&(!!draft||!!model.source_recipe||ext==='mesh'||state.resources.some(r=>r.source_uid===appearance?.source_uid&&r.relative_path?.toLowerCase().endsWith('.mesh')));
 const controllerKey=JSON.stringify([draft,model?.source_recipe,model?.source_mesh_override,model?.reuse_model_uid,appearance,state.sources.map(({components,...s})=>s),state.resources,state.models.filter(m=>m.model_uid===model?.reuse_model_uid)]);
 useEffect(()=>{
  setMessage('');setIconError('');if(!active||offline||!host.current||(!pdx&&(!selected||!['obj','glb','tga'].includes(ext||''))))return;
  const abort=new AbortController();
  let disposed=false,object:THREE.Object3D|undefined,renderer:THREE.WebGLRenderer|undefined,controls:OrbitControls|undefined;
  const element=host.current;delete element.dataset.previewReady;const scene=new THREE.Scene();const camera=new THREE.PerspectiveCamera(40,1,.01,10000);
  const observer=new ResizeObserver(()=>{if(renderer){const w=element.clientWidth,h=element.clientHeight;renderer.setSize(w,h);camera.aspect=w/Math.max(h,1);camera.updateProjectionMatrix();}});
  // Turn models clockwise by 90 degrees in the initial view, keeping the front visible.
  const side=pdx||ext==='obj'||ext==='glb' ? -1 : 1;
  const light=new THREE.DirectionalLight(0xffffff,pdx?3.6:3);
  if(pdx)light.position.set(-2,6,3);
  else light.position.set(3*side,5,4);
  scene.add(light,new THREE.HemisphereLight(0xffffff,0x606060,pdx?1.8:3));
  try{renderer=new THREE.WebGLRenderer({alpha:true,antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,2));element.appendChild(renderer.domElement);observer.observe(element);controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=true;
   const url='/api/resource?project='+projectId+'&uid='+encodeURIComponent(selected?.resource_uid||'');
   const display=(obj:THREE.Object3D)=>{
    if(disposed){disposeObject(obj);return;}
    object=obj;
    scene.add(obj);
    const flat=!pdx&&ext==='tga';
    const box=new THREE.Box3().setFromObject(obj,true);
    const center=box.getCenter(new THREE.Vector3());
    const diagonal=box.getSize(new THREE.Vector3()).length()||1;
    if(pdx)setupPdxShadows(renderer!,scene,light,obj,center,diagonal);
    const direction=new THREE.Vector3(side,flat ? .6 : .5,1);
    camera.aspect=element.clientWidth/Math.max(1,element.clientHeight)||1;
    const distance=flat?Math.max(diagonal,1)*direction.length():
     initialDistance(obj,center,direction,diagonal,camera);
    camera.position.copy(center).addScaledVector(direction.normalize(),distance);
    camera.near=flat ? .01 : diagonal/1000;
    camera.far=Math.max(diagonal,distance)*100;
    camera.updateProjectionMatrix();
    controls!.target.copy(center);
    controls!.update();
    controls!.saveState();
    renderer!.setSize(element.clientWidth,element.clientHeight);
    renderer!.render(scene,camera);
    element.dataset.previewReady='true';
   };
   const fail=(e:unknown)=>{if(!disposed)setMessage('预览失败：'+String(e));};
   if(pdx&&!draft&&['@utt','@game',''].includes(model?.source_recipe?.source_path)){setMessage(t('请连接模型来源目录'));}
   else if(pdx){loadPdxPreview(model!.model_uid,abort.signal,projectId,draft).then(result=>{if(disposed){disposeObject(result.object);return;}element.title=result.object.userData.materialNotes||'';display(result.object);setMessage(result.warnings.filter(w=>!/^(静态绑定姿态|此外观含 attach|直接网格预览)/.test(w)).join('；'));}).catch(e=>{if(!disposed)fail(e);});}
   if(!pdx&&ext==='obj')fetch(url).then(r=>{if(!r.ok)throw Error('资源读取失败');return r.text();}).then(text=>display(new OBJLoader().parse(text))).catch(fail);
   if(!pdx&&ext==='glb'){const manager=new THREE.LoadingManager();manager.setURLModifier(uri=>{if(uri.startsWith('blob:')||uri.startsWith('data:'))return uri;throw Error('GLB 必须内嵌贴图；不加载外部网址');});fetch(url).then(r=>{if(!r.ok)throw Error('资源读取失败');return r.arrayBuffer();}).then(buffer=>new GLTFLoader(manager).parse(buffer,'',g=>display(g.scene),fail)).catch(fail);}
   if(!pdx&&ext==='tga'){const done=(texture:THREE.Texture)=>{texture.colorSpace=THREE.SRGBColorSpace;const img=texture.image as {width:number;height:number};display(new THREE.Mesh(new THREE.PlaneGeometry(img.width/img.height,1),new THREE.MeshBasicMaterial({map:texture,side:THREE.DoubleSide,transparent:true})));};new TGALoader().load(url,done,undefined,fail);}
   renderer.setAnimationLoop(()=>{controls?.update();renderer?.render(scene,camera);});
  }catch(e){setMessage(String(e));}
  return()=>{disposed=true;abort.abort();observer.disconnect();renderer?.setAnimationLoop(null);controls?.dispose();if(object)disposeObject(object);light.shadow.dispose();renderer?.dispose();element.removeAttribute('title');element.replaceChildren();};
 },[active,projectId,offline,icon?.resource_uid,selected?.resource_uid,ext,pdx,model?.model_uid,controllerKey]);
 const resourceImage=!offline&&selected&&['png','jpg','jpeg','dds'].includes(ext||'')?'/api/resource?project='+projectId+'&uid='+encodeURIComponent(selected.resource_uid)+(ext==='dds'?'&preview=1':''):'';
 const iconExt=icon?.relative_path.split('.').pop()?.toLowerCase();
 const picked=model?.manual_icon??(model?.source_inventory?.plugin_card||model?.source_inventory?.relation)?.icon_path;
 const iconImage=model?.pending_family&&picked&&!icon?'/api/preparation-icon?project='+projectId+'&uid='+encodeURIComponent(model.model_uid)+(model.manual_icon?'&choice='+encodeURIComponent(model.manual_icon):''):!offline&&icon?'/api/resource?project='+projectId+'&uid='+encodeURIComponent(icon.resource_uid)+(iconExt==='dds'?'&preview=1':''):'';
 const failure=offline?'':[message,iconError].filter(Boolean).map(localizeMessage).join(' · ');
 if(draft)return <section className="unit-preview"><div className="model-viewport"><div ref={host} className="preview-canvas"/></div>{message&&<div role="alert" className="preview-error">{localizeMessage(message)}</div>}</section>;
 return <section className="unit-preview"><div className="model-viewport"><div ref={host} className="preview-canvas"/>{offline?<span>{t("请在「选择 Mod」中连接 UTT")}</span>:pdx?null:!selected?<span>{model?t("3D 预览未关联；可在模型导入时选择 GLB / OBJ"):t("选择型号查看 3D 预览")}</span>:resourceImage?<img src={resourceImage} alt={t("资源预览")}/>:ext==='mesh'?<span>{t("选择并保存具体型号后显示 PDX 静态预览")}</span>:!['obj','glb','tga'].includes(ext||'')?<span>{selected.relative_path}</span>:null}</div><div className="preview-info"><div className="preview-identity"><div className="icon-preview-box">{iconImage?<img src={iconImage} alt={t("装备图标")} onError={()=>setIconError(t('图标图片预览失败'))}/>:<span>{t("暂无图标")}</span>}</div><div className="preview-title"><strong>{localName||uiName(model)||t("选择型号")}</strong><div className="preview-byline"><span title={model?.author}>{t("作者：")}{model?.author||'—'}</span>{failure&&<div className="preview-error" role="alert" title={failure}>{failure}</div>}</div></div></div><span>{t("局内名称：")}{model?.registration_record?.类别==='海军通用池'?t("通用池 · 由游戏命名"):model?localName||(uiLanguage()==='en'?label?.display_en||label?.display:label?.display)||t("正在读取名称"):'—'}</span><span>{t("标准名称：")}<code>{model?label?.standard||t("待完成编号与链路配置"):'—'}</code></span><span>UUID：<code>{model?.model_uid||'—'}</code></span></div></section>;
}
// Keep the focus at the world-space bounding box midpoint. Fit the actual mesh
// vertices to the perspective frustum so empty corners do not push the camera back.
function initialDistance(object:THREE.Object3D,center:THREE.Vector3,direction:THREE.Vector3,
                         diagonal:number,camera:THREE.PerspectiveCamera){
 const back=direction.clone().normalize();
 const right=new THREE.Vector3().crossVectors(camera.up,back).normalize();
 const up=new THREE.Vector3().crossVectors(back,right);
 const halfHeight=Math.tan(THREE.MathUtils.degToRad(camera.fov/2))*.92;
 const halfWidth=halfHeight*camera.aspect;
 const point=new THREE.Vector3();
 let distance=diagonal*.84;
 object.traverseVisible(node=>{
  const mesh=node as THREE.Mesh;
  if(!mesh.isMesh)return;
  const count=mesh.geometry.getAttribute('position')?.count||0;
  for(let i=0;i<count;i++){
   mesh.getVertexPosition(i,point).applyMatrix4(mesh.matrixWorld).sub(center);
   const depth=point.dot(back);
   distance=Math.max(distance,depth+Math.abs(point.dot(right))/halfWidth,
                              depth+Math.abs(point.dot(up))/halfHeight);
  }
 });
 return distance;
}

function disposeObject(object:THREE.Object3D){object.traverse(child=>{const mesh=child as THREE.Mesh;mesh.geometry?.dispose();const materials=Array.isArray(mesh.material)?mesh.material:[mesh.material];materials.filter(Boolean).forEach(m=>{for(const value of Object.values(m))if(value instanceof THREE.Texture)value.dispose();m.dispose();});});}

