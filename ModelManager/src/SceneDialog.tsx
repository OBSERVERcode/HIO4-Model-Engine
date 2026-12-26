import {uiLanguage} from './i18n';
import {useIllustratedImport} from './illustratedImport';
import {t as uiText} from './i18n';
import {useEffect,useState} from 'react';
import {Button,DialogContent,DialogActions,Field,Input,Spinner} from '@fluentui/react-components';
import {t} from './i18n';
import PathField from './PathField';
import AssetPreview from './AssetPreview';
import {useProjectBridge,type Row,type Snapshot} from './api';
import './scene.css';

const roles:Record<string,string>={body:'主体',crew:'乘员',weapon:'武器',extra:'外挂'};
import type {ImportPane} from './ModelImportDialog';
import {TextureInputs,TextureImage,channels,type Picture} from './ImportTextures';
const basename=(path:string)=>path.split(/[\\/]/).pop();
const empty=(role:string,parent:number):Row=>({role,parent,mesh:'',anchor:'',anchors:[],materials:[],animations:[],offset:[0,0,0],angles:[0,0,0],scale:1});
function suggested(role:string,parent?:Row){
 const points:string[]=parent?.anchors||[];
 if(role==='weapon')return points.find(p=>/\/right_hand_node$/i.test(p))||points.find(p=>/\/(righthand|hand_r)$/i.test(p))||'';
 const pattern=role==='crew'?/\/(passenger|seat|infantry|driver)1?$/i:null;
 return pattern?points.find(p=>pattern.test(p))||'':'';
}
export default function SceneDialog({model,snapshot,revision,onClose,onImported,busy,setBusy,active,transfer,consume}:ImportPane&{transfer?:Row;consume:()=>void}){
 const bridge=useProjectBridge();
 const illustrated=useIllustratedImport();
 const [parts,setParts]=useState<Row[]>(()=>model.source_recipe?.scene?.parts||[empty('body',-1)]);
 const [index,select]=useState(0),[mode,setMode]=useState('file'),[folder,setFolder]=useState('');
 const [meshes,setMeshes]=useState<string[]>([]),[error,setError]=useState('');
 const [draft,preview]=useState<Row>(),[notices,notify]=useState<string[]>([]);
 const [bindPose,setBindPose]=useState(false);
 const people=parts.filter(p=>p.anchors.some((k:string)=>/^bone\/right_?hand$/i.test(k)));
 const hasIdle=people.some(p=>p.animations.some((a:Row)=>a.state==='idle'&&a.file));
 const [source,setSource]=useState('');
 const part=parts[index],parent=parts[part.parent];
 const [picture,show]=useState<Picture>(),[slot,setSlot]=useState(0);
 const slotIndex=part.materials[slot]?slot:0;
 const preselected=Object.keys(channels).find(k=>part.pending?.[k]);
 const image=picture||(!part.materials.length&&preselected?{path:part.pending[preselected],label:channels[preselected]}:undefined);
 const waiting=parts.some(p=>Object.values(p.pending||{}).some(Boolean));
 const missing=parts.reduce((n,p)=>n+p.materials.reduce((sum:number,m:Row)=>sum+m.required.filter((ch:string)=>!m[ch]).length,0),0);
 const ready=!waiting&&parts.every(p=>(!p.anchor||parts[p.parent]?.anchors.includes(p.anchor))&&p.materials.length&&p.materials.every((m:Row)=>m.required.every((ch:string)=>!!m[ch]))&&p.animations.every((a:Row)=>a.state&&a.file));
 function change(next:Row[]){setParts(next);preview(undefined);setError('');}
 function patch(values:Row){change(parts.map((p,i)=>i===index?{...p,...values}:p));}
 useEffect(()=>{
   if(transfer?.scene){setBindPose(false);change(transfer.scene.parts);focus(0);notify(transfer.warnings||[]);consume();}
 },[transfer]);
 function applyPending(incoming:Row){
   const pending=Object.fromEntries(Object.entries(part.pending||{}).filter(([,path])=>path));
   return incoming.materials.length===1?
     {...incoming,materials:[{...incoming.materials[0],...pending}],pending:{}}:{...incoming,pending};
 }
 function focus(i:number){select(i);show(undefined);setSlot(0);notify([]);setError('');}
 function add(role:string){
   const owner=role==='crew'?0:role==='weapon'&&parts.some(p=>p.role==='crew')&&part.role!=='crew'?parts.findIndex(p=>p.role==='crew'):index;
   change([...parts,{...empty(role,owner),anchor:suggested(role,parts[owner])}]);focus(parts.length);
 }
 function remove(){
   const next=parts.filter((_,i)=>i!==index).map(p=>p.parent>index?{...p,parent:p.parent-1}:p);
   change(next);focus(part.parent);
 }
 async function inspect(request:Row){
   setBusy(true);setError('');notify([]);
   try{
     const result=await bridge<Row>('scene_inspect',{revision,...request});
     if(request.folder)setMeshes(result.meshes);
     notify(result.warnings||[]);show(undefined);setSlot(0);
     if(result.scene){
       if(index===0&&parts.length===1)change(result.scene.parts.map((p:Row,i:number)=>i?p:applyPending(p)));
       else result.part=result.scene.parts[0];
     }
     if(result.part){
       const {role,parent,anchor,offset,angles}=part;
       patch({label:'',...applyPending(result.part),role,parent,anchor,offset,angles});
     }
   }catch(e){setError(String(e));}finally{setBusy(false);}
 }
 async function save(){
   setBusy(true);setError('');
   try{
     const r=await illustrated.run('scene_save',{revision,model_uid:model.model_uid,scene:{parts}});
     onImported(r.snapshot,r.report);onClose();
   }catch(e){setError(String(e));}finally{setBusy(false);}
 }
 const canPreview=active&&parts.every(p=>p.materials.length&&(!p.anchor||parts[p.parent]?.anchors.includes(p.anchor)));
 useEffect(()=>{
   if(!canPreview)return;
   const id=setTimeout(()=>preview({bind_pose:bindPose,parts:parts.map(p=>({...p,animations:p.animations.filter((a:Row)=>a.state&&a.file)}))}),350);
   return ()=>clearTimeout(id);
 },[canPreview,parts,bindPose]);
 const name=(i:number)=>(i+1)+' · '+uiText(roles[parts[i].role])+' '+(parts[i].label||basename(parts[i].mesh)||uiText('待选择'));
 const updateClip=(n:number,value:Row)=>patch({animations:part.animations.map((a:Row,i:number)=>n===i?{...a,...value}:a)});
 return <>
   <DialogContent>
    <fieldset disabled={busy} className="scene-layout scene-sources">
      <div className="mode-segments import-sources">{[['file','逐项选文件'],['folder','整个文件夹'],['model','已有型号']].map(([key,label])=><button key={key} aria-pressed={mode===key} className={mode===key?'active':''} onClick={()=>setMode(key)}>{key==='file'&&uiLanguage()==='en'?'Select files':uiText(label)}</button>)}</div>
     <div className="scene-left">
      <div className="mode-segments">{parts.map((p,i)=><button key={i} title={p.mesh} className={i===index?'active':''} onClick={()=>focus(i)}>{name(i)}</button>)}</div>
      <div className="scene-row">{['crew','weapon','extra'].map(role=><Button key={role} disabled={!part.mesh||parts.length>=24} onClick={()=>add(role)}>＋ {uiText(roles[role])}</Button>)}
       {index>0&&<Button disabled={parts.some(p=>p.parent===index)} onClick={remove}>{uiText("移除部件")}</Button>}
      </div>

      {mode==='model'?<>
       <Field label={uiText("选择来源型号")}><select value={source} onChange={e=>setSource(e.target.value)}>
        <option value="">{uiText("选择带有网格来源的型号")}</option>
        {snapshot.state.models.filter(m=>!m.deleted&&m.source_recipe).map(m=><option key={m.model_uid} value={m.model_uid}>{uiLanguage()==='en'?m.name_en||m.name_zh:m.name_zh||m.name_en} · {m.source_entity}</option>)}
       </select></Field>
       <Button disabled={!source} onClick={()=>inspect({from_uid:source})}>{uiText("读取外观副本")}</Button>
       <small>{uiText("单独的主体可载入完整自建组合。作为部件导入时只取主网格和材质。原有声明的挂件需重新配置。")}</small>
      </>:mode==='folder'?<>
       <PathField label={uiText("模型文件夹")} directory value={folder} onChange={v=>{setFolder(v);setMeshes([]);}} onPick={v=>{setFolder(v);setMeshes([]);void inspect({folder:v});}}/>
       <Button disabled={!folder} onClick={()=>inspect({folder})}>{uiText("识别文件夹")}</Button>
       {meshes.length>0&&<Field label={uiText("为当前部件选取网格")} required><select value={meshes.includes(part.mesh)?part.mesh:''} onChange={e=>inspect({folder,mesh:e.target.value})}><option value="" disabled>{uiText("选择 .mesh")}</option>{meshes.map(p=><option key={p} value={p}>{p.slice(folder.length)}</option>)}</select></Field>}
      </>:<>
       <PathField required kind="mesh" label={uiText("3D 模型 · .mesh")} value={part.mesh} onChange={mesh=>{show(undefined);setSlot(0);patch({mesh,materials:[],anchors:[],animations:[],label:''});if(/\.mesh$/i.test(mesh))void inspect({mesh});}}/>
       <div className="scene-row"><Button disabled={!part.mesh} onClick={()=>inspect({mesh:part.mesh})}>{uiText("识别网格与配套文件")}</Button>
        {!index&&model.source_recipe&&!model.source_recipe.scene&&<Button onClick={()=>inspect({from_uid:model.model_uid})}>{uiText("提取当前主网格与贴图")}</Button>}</div>
      </>}
      {busy&&<Spinner size="tiny" label={uiText("正在处理本地资源")}/>}
      {notices.length>0&&<small>{notices.join(' · ')}</small>}
      {mode!=='file'&&part.mesh&&<small title={part.mesh}>{uiText("当前网格 ·")} {part.label||basename(part.mesh)}</small>}
      {parent&&<>
       <div className="scene-pair">
        <Field label={uiText("挂到哪个部件")}><select value={part.parent} onChange={e=>{const i=Number(e.target.value);patch({parent:i,anchor:suggested(part.role,parts[i])});}}>{parts.slice(0,index).map((_,i)=><option key={i} value={i}>{name(i)}</option>)}</select></Field>
        <Field label={uiText("挂点或骨骼")}><select value={part.anchor} onChange={e=>patch({anchor:e.target.value})}><option value="">{uiText("原点 · 自由坐标")}</option>{part.anchor&&!parent.anchors.includes(part.anchor)&&<option disabled value={part.anchor}>{uiText("原挂点失效，请重选")}</option>}{parent.anchors.map((key:string)=><option key={key} value={key}>{key.replace('locator/','挂点 / ').replace('bone/','骨骼 / ')}</option>)}</select></Field>
       </div>
       <details className="scene-adjust"><summary>{uiText("调整位移与旋转 ·")} {part.offset.join(' / ')}　{part.angles.join('° / ')}°</summary>
       {['offset','angles'].map(key=><div key={key} className="scene-vector"><span>{key==='offset'?uiText("位移"):uiText("旋转 °")}</span>{['X','Y','Z'].map((axis,i)=><Field key={axis} label={axis}><Input type="number" step={key==='offset'?0.05:5} value={String(part[key][i])} onChange={(_,d)=>patch({[key]:part[key].map((v:string,j:number)=>j===i?d.value:v)})}/></Field>)}</div>)}
       </details>
      </>}
      <TextureInputs key={index} materials={part.materials} pending={part.pending||{}} slot={slotIndex}
       select={i=>{setSlot(i);show(undefined);}} update={(materials,pending)=>{show(undefined);patch({materials,pending});}} show={show}/>
      <Field label={uiText("缩放倍数")}><Input type="number" min={0.0001} step={0.05} value={String(part.scale)} onChange={(_,d)=>patch({scale:d.value})}/></Field>
      <div className="scene-section"><strong>{uiText("动画 · 静态模型可留空")}</strong>
       {part.animations.map((a:Row,n:number)=><div className="scene-clip" key={n}>
        <Field label={uiText("状态")} required><Input value={a.state} onChange={(_,d)=>updateClip(n,{state:d.value})}/></Field>
        <PathField required kind="animation" label={uiText("动画文件 · .anim")} value={a.file} onChange={file=>updateClip(n,{file})}/>
        <Button onClick={()=>patch({animations:part.animations.filter((_:Row,i:number)=>i!==n)})}>{uiText("移除")}</Button>
       </div>)}
       <Button disabled={!part.mesh} onClick={()=>patch({animations:[...part.animations,{state:['idle','move','attack'].find(s=>!part.animations.some((a:Row)=>a.state===s))||'',file:''}]})}>{uiText("＋ 添加动画状态")}</Button>
      </div>
     </div>
     <div className="scene-right">
      <div className="scene-row"><strong>{image?uiText("贴图预览 ·")+image.label:people.length?t(hasIdle&&!bindPose?'组合预览 · 待机首帧':'组合预览 · 绑定姿势'):t('组合预览 · 静态姿态')}</strong>
       {!image&&hasIdle&&<Button size="small" data-bind-pose aria-pressed={bindPose} onClick={()=>{preview(undefined);setBindPose(!bindPose);}}>{t(bindPose?'返回待机首帧':'查看绑定姿势')}</Button>}
       {image&&part.materials.length>0&&<Button size="small" onClick={()=>show(undefined)}>{uiText("返回组合")}</Button>}</div>
      {active&&image?<TextureImage {...image}/>:active&&draft?<AssetPreview state={snapshot.state} model={model} draft={draft}/>:
       <div className="scene-placeholder">{canPreview?<Spinner size="tiny" label={uiText("正在读取模型…")}/>:part.materials.length?uiText('请检查各部件网格与挂点。'):uiLanguage()==='en'?'Select a .mesh, folder or existing model. Select a texture thumbnail to inspect it.':'选择 .mesh、文件夹或已有型号。也可以先导入贴图，点击缩略图查看原图。'}</div>}
      {waiting&&<small role="status">{uiText("预选贴图尚未绑定，请选中对应部件和材质槽后应用。")}</small>}
      {!!missing&&<small role="status">{uiText("组合缺少")} {missing} {uiText("项必填贴图，补齐后可保存。")}</small>}
      <small>{uiText("拖动旋转，滚轮缩放。先选车体再加乘员，选中乘员后加武器。没有合适的挂点时，请用自由坐标调整位置。")}</small>
      <small>{t('保存只应用当前页，并关闭导入窗口。保留型号与国家设置，源文件不会被修改。')}</small>
     </div>
    </fieldset>
   </DialogContent>
   <DialogActions>
    {error&&<span role="alert" className="preview-error">{error}</span>}
    <Button disabled={busy} onClick={onClose}>{uiText("取消")}</Button>
    <Button disabled={busy||!ready} appearance="primary" data-scene-save onClick={save}>{uiText("保存组合")}</Button>
   </DialogActions>
 </>;
}
