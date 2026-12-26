import {useIconFlag} from './ModelIcons';
import IconFrame from './IconFrame';
import LoadingRing,{LoadingImage} from './LoadingRing';
import {ProjectActive} from './api';
import {useContext,useLayoutEffect} from 'react';
import {createPortal} from 'react-dom';
import {FullScreenMaximize20Regular,Dismiss20Regular} from '@fluentui/react-icons';
import PreviewStats,{previewStats} from './PreviewStats';
import ArtworkPanel,{DesignerContour} from './ArtworkPanel';
import type {PreviewSource} from './Artwork';
import {useProjectId} from './api';
import {localizeMessage,t,uiName,uiLanguage} from './i18n';
import {useEffect,useRef,useState} from 'react';
import {type Row,type State} from './api';
import * as THREE from 'three';
import {setupPdxShadows,previewLight} from './PdxLighting';
import {artworkProfile,renderIcon,disposeObject} from './RenderedIcons';
export {artworkProfile,disposeObject} from './RenderedIcons';
import {loadPdxPreview} from './PdxPreview';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {OBJLoader} from 'three/addons/loaders/OBJLoader.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {TGALoader} from 'three/addons/loaders/TGALoader.js';
export default function AssetPreview({state,model,number,resourceUid,label,countryCard,draft,contourTarget,roleHint,onIcon,onSource}:{number?:string;onSource?:(source?:PreviewSource)=>void;onIcon?:(uid:string,url:string)=>void;contourTarget?:HTMLDivElement|null;roleHint?:string;draft?:Row;countryCard?:Row;label?:{display:string;display_en?:string;standard:string;pool_name:boolean};state:State;model?:Row;resourceUid?:string}){
 const iconFlag=useIconFlag();
 const projectId=useProjectId();
 const active=useContext(ProjectActive);
 const appearance=state.appearances.find(a=>a.appearance_uid===model?.appearance_uid);
 const localName=countryCard?.key||countryCard?.[uiLanguage()];
 const override=countryCard?.icon||model?.game_card?.icon;
 const linkedIcon=override?state.icons.find(i=>i.icon_uid===override):state.icons.find(i=>i.model_uid===model?.model_uid&&i.enabled!==false)||state.icons.find(i=>!i.model_uid&&i.family_uid===model?.family_uid&&i.enabled!==false);
 const icon=override==='原版'?undefined:state.resources.find(r=>r.resource_uid===(linkedIcon?.resource_uid||appearance?.icon_resource_uid));
 const selected=state.resources.find(r=>r.resource_uid===(resourceUid||appearance?.preview_resource_uid));
 const offline=!draft&&!model?.source_inventory&&state.project.utt_assignment_version===2&&!state.sources.some(s=>s.name?.includes('3413890094')&&s.root_path&&s.root_path!=='@utt');
 const profile=artworkProfile(state,model,roleHint);
 const autoWidth=model&&!draft&&!model.pending_family&&!model.model_uid?.startsWith('@host:')&&!model.high_icon_png&&!model.side_icon_png&&!countryCard?.icon&&!model.game_card?.icon?profile.iconWidth:undefined;
 const [generated,setGenerated]=useState<{uid:string;url:string}>();
 const notifyIcon=useRef(onIcon);
 notifyIcon.current=onIcon;
 const [iconError,setIconError]=useState('');
 const [stats,setStats]=useState<ReturnType<typeof previewStats>>();
 const [large,setLarge]=useState(false);
 const [source,setSource]=useState<PreviewSource>();
 useEffect(()=>{onSource?.(source);return ()=>onSource?.(undefined)},[source,onSource]);
 const inline=useRef<HTMLElement>(null),dialog=useRef<HTMLDialogElement>(null),expand=useRef<HTMLButtonElement>(null);
 const [holder]=useState(()=>{const el=document.createElement('div');el.className='preview-holder';return el;});
 // Keep one canvas, renderer and orbit controller as the preview moves into the top layer.
 useLayoutEffect(()=>{
  const modal=dialog.current;
  (modal||inline.current)!.appendChild(holder);
  if(modal){
   modal.showModal();
   modal.querySelector<HTMLButtonElement>('.preview-zoom')?.focus();
  }
  return ()=>{modal?.close();holder.remove();};
 },[large,holder]);
 useEffect(()=>{if(!active)setLarge(false);},[active]);
 const [rendering,setRendering]=useState(false);
 const host=useRef<HTMLDivElement>(null);const[message,setMessage]=useState('');
 const ext=selected?.relative_path.split('.').pop()?.toLowerCase();
 const pdx=!!model&&(!!draft||!!model.source_recipe||ext==='mesh'||state.resources.some(r=>r.source_uid===appearance?.source_uid&&r.relative_path?.toLowerCase().endsWith('.mesh')));
 const controllerKey=JSON.stringify([draft,model?.source_recipe,model?.source_mesh_override,model?.reuse_model_uid,appearance,state.sources.map(({components,...s})=>s),state.resources,state.models.filter(m=>m.model_uid===model?.reuse_model_uid)]);
 useEffect(()=>{
  setSource(undefined);setGenerated(undefined);
  setRendering(false);setStats(undefined);setMessage('');setIconError('');if(!active||offline||!host.current||(!pdx&&(!selected||!['obj','glb','tga'].includes(ext||''))))return;
  setRendering(true);
  const abort=new AbortController();
  let disposed=false,object:THREE.Object3D|undefined,renderer:THREE.WebGLRenderer|undefined,controls:OrbitControls|undefined;
  const element=host.current;delete element.dataset.previewReady;const scene=new THREE.Scene();const camera=new THREE.PerspectiveCamera(40,1,.01,10000);
  let refit:(()=>void)|undefined;
  const renderedSize=new THREE.Vector2();
  const observer=new ResizeObserver(()=>{
   const w=element.clientWidth,h=element.clientHeight;
   if(!renderer||!w||!h||disposed)return;
   renderer.getSize(renderedSize);
   if(renderedSize.x===w&&renderedSize.y===h&&camera.aspect===w/h)return;
   renderer.setSize(w,h);
   if(camera.aspect!==w/h){camera.aspect=w/h;refit?.();camera.updateProjectionMatrix();}
   // Resizing clears WebGL's drawing buffer. Paint immediately even in a throttled window.
   if(object)renderer.render(scene,camera);
  });
  // Turn models clockwise by 90 degrees in the initial view, keeping the front visible.
  const side=pdx||ext==='obj'||ext==='glb' ? -1 : 1;
  const light=previewLight(scene,pdx,side);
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
    if(!flat){
     let fit=distance;
     refit=()=>{
      const next=initialDistance(obj,center,direction,diagonal,camera);
      const target=controls!.target;
      camera.position.sub(target).multiplyScalar(next/fit).add(target);
      fit=next;
     };
    }
    renderer!.setSize(element.clientWidth,element.clientHeight);
    renderer!.render(scene,camera);
    element.dataset.previewReady='true';setRendering(false);
    if(!flat){
     setStats(previewStats(obj));
     const current={renderer:renderer!,scene,object:obj,camera,pdx};
     setSource(current);
     return current;
    }
   };
   const fail=(e:unknown)=>{if(!disposed)setMessage('预览失败：'+String(e));};
   if(pdx&&!draft&&['@utt','@game',''].includes(model?.source_recipe?.source_path)){setMessage(t('请连接模型来源目录'));}
   else if(pdx){
    const uid=model!.model_uid;
    loadPdxPreview(uid,abort.signal,projectId,draft).then(async result=>{
     if(disposed){disposeObject(result.object);return;}
     element.title=result.object.userData.materialNotes||'';
     const current=display(result.object);
     setMessage(result.warnings.filter(w=>!/^(静态绑定姿态|此外观含 attach|直接网格预览)/.test(w)).join('；'));
     if(!current||!autoWidth)return;
     // Avoid rendering transient selections while navigating through the list.
     await new Promise(resolve=>setTimeout(resolve,100));
     if(disposed)return;
     try{
      const start=performance.now();
      const url=renderIcon(current,autoWidth,true).toDataURL();
      element.dataset.iconMs=String(Math.round(performance.now()-start));
      setGenerated({uid,url});
      notifyIcon.current?.(uid,url);
     }catch(e){if(!disposed)setIconError(String(e));}
    }).catch(e=>{if(!disposed)fail(e);});
   }
   if(!pdx&&ext==='obj')fetch(url).then(r=>{if(!r.ok)throw Error('资源读取失败');return r.text();}).then(text=>display(new OBJLoader().parse(text))).catch(fail);
   if(!pdx&&ext==='glb'){const manager=new THREE.LoadingManager();manager.setURLModifier(uri=>{if(uri.startsWith('blob:')||uri.startsWith('data:'))return uri;throw Error('GLB 必须内嵌贴图；不加载外部网址');});fetch(url).then(r=>{if(!r.ok)throw Error('资源读取失败');return r.arrayBuffer();}).then(buffer=>new GLTFLoader(manager).parse(buffer,'',g=>display(g.scene),fail)).catch(fail);}
   if(!pdx&&ext==='tga'){const done=(texture:THREE.Texture)=>{texture.colorSpace=THREE.SRGBColorSpace;const img=texture.image as {width:number;height:number};display(new THREE.Mesh(new THREE.PlaneGeometry(img.width/img.height,1),new THREE.MeshBasicMaterial({map:texture,side:THREE.DoubleSide,transparent:true})));};new TGALoader().load(url,done,undefined,fail);}
   renderer.setAnimationLoop(()=>{controls?.update();renderer?.render(scene,camera);});
  }catch(e){setMessage(String(e));}
  return()=>{disposed=true;abort.abort();observer.disconnect();renderer?.setAnimationLoop(null);controls?.dispose();if(object)disposeObject(object);light.shadow.dispose();renderer?.dispose();element.removeAttribute('title');delete element.dataset.previewReady;element.replaceChildren();};
 },[active,projectId,offline,icon?.resource_uid,selected?.resource_uid,ext,pdx,model?.model_uid,autoWidth,controllerKey]);
 const resourceImage=!offline&&selected&&['png','jpg','jpeg','dds'].includes(ext||'')?'/api/resource?project='+projectId+'&uid='+encodeURIComponent(selected.resource_uid)+(ext==='dds'?'&preview=1':''):'';
 const iconExt=icon?.relative_path.split('.').pop()?.toLowerCase();
 const picked=model?.manual_icon??(model?.source_inventory?.plugin_card||model?.source_inventory?.relation)?.icon_path;
 const rendered=autoWidth&&generated&&generated.uid===model?.model_uid?generated.url:'';
 const stored=!draft&&!override&&(model?.high_icon_png||model?.side_icon_png);
 const iconImage=stored||rendered||(model?.pending_family&&picked&&!icon?'/api/preparation-icon?project='+projectId+'&uid='+encodeURIComponent(model.model_uid)+(model.manual_icon?'&choice='+encodeURIComponent(model.manual_icon):''):!offline&&icon?'/api/resource?project='+projectId+'&uid='+encodeURIComponent(icon.resource_uid)+(iconExt==='dds'?'&preview=1':''):'');

 const failure=offline?'':[message,iconError].filter(Boolean).map(localizeMessage).join(' · ');
 const enabled=!!(pdx||selected&&['obj','glb','tga'].includes(ext||'')||resourceImage)&&!offline;
 const en=uiLanguage()==='en';
 const zoomTitle=large?(en?'Close enlarged preview':'关闭放大预览'):(en?'Enlarge preview':'放大预览');
 function close(){
  setLarge(false);
  requestAnimationFrame(()=>expand.current?.focus({preventScroll:true}));
 }
 const content=<>
  {large&&source&&<ArtworkPanel {...profile} source={source} name={model?.source_recipe?.entity||localName||uiName(model)||selected?.relative_path||'model'} warning={localizeMessage(message)}/>}
  <div className="model-viewport">
   <div ref={host} className="preview-canvas"/>
   {active&&rendering&&!message&&<LoadingRing/>}
   {offline?<span>{t("请在项目设置的「选择 Mod 依赖」中连接 UTT")}</span>:pdx?null:!selected?<span>{model?t("3D 预览未关联；可在模型导入时选择 GLB / OBJ"):t("选择型号查看 3D 预览")}</span>:resourceImage?<LoadingImage src={resourceImage} alt={t("资源预览")}/>:ext==='mesh'?<span>{t("选择并保存具体型号后显示 PDX 静态预览")}</span>:!['obj','glb','tga'].includes(ext||'')?<span>{selected.relative_path}</span>:null}
  </div>
  <div className="preview-sidebar">
  {draft&&!large?(message&&<div role="alert" className="preview-error">{localizeMessage(message)}</div>):<div className="preview-info"><div className="preview-identity"><IconFrame className="icon-preview-box" auto={stored?(model?.high_icon_png?"high":"saved"):rendered?"temporary":undefined} flag={stored||rendered?iconFlag(state,model):undefined}>{iconImage?<LoadingImage src={iconImage} alt={t("装备图标")} onError={()=>setIconError(t('图标图片预览失败'))}/>:<span>{t("暂无图标")}</span>}</IconFrame><div className="preview-title"><strong title={localName||uiName(model)}>{localName||uiName(model)||t("选择型号")}</strong><div className="preview-meta">{[number,model?.first_service_year??state.families.find(f=>f.family_uid===model?.family_uid)?.first_service_year].filter(Boolean).join(' · ')}</div><div className="preview-byline"><span title={model?.author}>{en?'Author · ':t("作者：")}{model?.author||'—'}</span>{failure&&<div className="preview-error" role="alert" title={failure}>{failure}</div>}</div></div></div><span>{en?'In-game name · ':t("局内名称：")}{model?.registration_record?.类别==='海军通用池'?t("通用池 · 由游戏命名"):model?localName||(uiLanguage()==='en'?label?.display_en||label?.display:label?.display)||'—':'—'}</span><span hidden={!large}>{t("标准名称：")}<code>{model?label?.standard||t("待完成编号与链路配置"):'—'}</code></span><span hidden={!large}>UUID：<code>{model?.model_uid||'—'}</code></span></div>}
  {stats&&<PreviewStats inline={large||draft?.kind==='catalogue'} key={model?.model_uid} stats={stats} project={projectId} uid={pdx&&!draft&&!model?.source_recipe?.scene&&!model?.model_uid?.startsWith('@host:')?model?.model_uid:undefined}/>}
  </div>
  {(enabled||large)&&<button className="preview-zoom" type="button" ref={expand} aria-label={zoomTitle} title={zoomTitle}
    onClick={()=>large?close():setLarge(true)}>{large?<Dismiss20Regular/>:<FullScreenMaximize20Regular/>}</button>}
 </>;
 return <>
  <section className={'unit-preview'+(enabled?' has-preview-tools':'')} ref={inline}/>
  {large&&<dialog ref={dialog} role="dialog" aria-label={en?'Enlarged preview':'放大预览'} className="preview-large"
    onCancel={e=>{e.preventDefault();close();}} onClick={e=>{if(e.target===e.currentTarget)close();}}/>}
  {createPortal(content,holder)}
  {contourTarget&&createPortal(source?<DesignerContour source={source} fixedWing={profile.fixedWing}/>:
    rendering&&!message?<LoadingRing/>:<small>{en?'Model unavailable':'模型不可用'}</small>,contourTarget)}
 </>;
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
