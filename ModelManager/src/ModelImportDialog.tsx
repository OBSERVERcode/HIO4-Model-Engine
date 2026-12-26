import {useIllustratedImport} from './illustratedImport';
import {useRef,useState} from 'react';
import {Button,Dialog,DialogSurface,DialogBody,DialogTitle,DialogContent,DialogActions,Field,Spinner} from '@fluentui/react-components';
import {FlagButton} from './IconOptions';
import GameLibrary from './GameLibrary';
import SceneDialog from './SceneDialog';
import DeclarationPanel from './DeclarationPanel';
import PathField from './PathField';
import Select from './SearchSelect';
import AssetPreview from './AssetPreview';
import {useProjectBridge,type Snapshot,type Row} from './api';
import {countryInfo,unknownFlag} from './countries';
import {localizeMessage,t,uiLanguage} from './i18n';
import './scene.css';

const sections={scene:'模型与组合',entity:'来源实体',declaration:'声明与复用'};
type Tab=keyof typeof sections;
type Props={model?:Row;snapshot:Snapshot;revision:number;open:boolean;onClose:()=>void;
 onImported:(s:Snapshot,r:Row)=>void;initial?:Tab;batch?:boolean;batchStart?:string;
 staged?:(r:Row)=>void;onScanning:(active:boolean)=>void};
export type ImportPane=Omit<Props,'model'|'open'>&{model:Row;active:boolean;busy:boolean;setBusy:(b:boolean)=>void};

export default function ModelImportDialog(props:Props){
 if(!props.open)return null;
 if(props.batch)return <BatchDialog {...props}/>;
 if(!props.model)return null;
 return <Workspace key={props.model.model_uid} {...props} model={props.model}/>;
}

function Workspace(props:Props&{model:Row}){
 const [tab,setTab]=useState<Tab>(props.initial||'scene');
 const [visited,setVisited]=useState<Tab[]>([tab]);
 const [busy,setBusy]=useState(false);
 const [transfer,setTransfer]=useState<Row>();
 function go(next:Tab){
   if(busy)return;
   setTab(next);setVisited(old=>old.includes(next)?old:[...old,next]);
 }
 const {model,onClose}=props;
 const pane=(name:Tab)=>({...props,busy,setBusy,active:tab===name});
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open&&!busy)onClose();}}>
  <DialogSurface className="dialog-long scene-dialog"><DialogBody>
   <DialogTitle><div className="import-title">
    <span title={t("切换页面保留草稿，确认时只保存当前页")}>{t('导入与自由组合')} · {uiLanguage()==='en'?model.name_en||model.name_zh:model.name_zh||model.name_en}</span>
    <div className="mode-segments" role="group" aria-label={t('导入类型')}>
     {(Object.keys(sections) as Tab[]).map(key=><button type="button" key={key} data-import-pane={key}
       className={tab===key?'active':''} aria-pressed={tab===key} disabled={busy}
       onClick={()=>go(key)}>{t(sections[key])}</button>)}
    </div>
   </div></DialogTitle>
   {visited.map(key=><div key={key} className="import-pane" data-pane={key} hidden={tab!==key}>
     {key==='scene'?<SceneDialog {...pane(key)} transfer={transfer} consume={()=>setTransfer(undefined)}/>:
      key==='entity'?<SourcePane {...pane(key)} start="folder"/>:
      <DeclarationPanel {...pane(key)} toScene={result=>{setTransfer(result);go('scene');}}/>}
   </div>)}
  </DialogBody></DialogSurface>
 </Dialog>;
}

function BatchDialog(props:Props){
 const [busy,setBusy]=useState(false);
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open&&!busy)props.onClose();}}>
   <DialogSurface className="dialog-long scene-dialog" data-batch-import><DialogBody>
    <DialogTitle>{t("扫描来源")} · {props.snapshot.state.project.name}</DialogTitle>
    <div className="import-pane"><SourcePane {...props} model={undefined} start={props.batchStart||'folder'} active busy={busy} setBusy={setBusy}/></div>
   </DialogBody></DialogSurface>
 </Dialog>;
}

function SourcePane({staged,start,onClose,onImported,onScanning,busy,setBusy,model,snapshot,revision,active}:Omit<ImportPane,'model'>&{model?:Row;start:string}){
 const one=!!model;
 const illustrated=useIllustratedImport();
 const [flags,setFlags]=useState(!!snapshot.state.project.icon_flags);
 const [deps,setDeps]=useState<string[]>([]),[scope,setScope]=useState(snapshot.state.project.game_root?'new':'all');
 const [scanning,setScanning]=useState(false),[error,setError]=useState('');
 const [folder,setFolder]=useState(''),[entities,list]=useState<string[]>([]),[entity,pick]=useState('');
 const [message,notify]=useState(''),[mode,setMode]=useState(start||'folder'),[fileText,setFileText]=useState('');
 const files=mode==='files'?fileText.split(/\r?\n/).map(x=>x.trim()).filter(Boolean):[];
 const game=mode==='game';
 const input=mode==='files'?files.length>0:!!folder;
 const [checked,setChecked]=useState<Set<string>>();
 const sourceRevision=useRef(0);
 const canSubmit=input&&!busy&&(game?!!entity:one?checked?.size===1:!checked||checked.size>0);
 function toggle(name:string){
   setChecked(current=>{
     const next=new Set(current);
     if(next.has(name))next.delete(name);else next.add(name);
     return next;
   });
 }
 function reset(){sourceRevision.current++;setChecked(undefined);list([]);pick('');notify('');setError('');}
 async function submit(){
   if(!canSubmit)return;
   setScanning(true);setBusy(true);onScanning(true);setError('');
   try{
     const source={
       source_path:folder.trim(),source_files:files,game_entity:game?entity:undefined,
       dependency_roots:[snapshot.state.project.game_root,...(game?[]:deps)].filter(Boolean)
     };
     if(model){
       const config={...source,mode:'entity',model_uid:model.model_uid,entity};
       const {snapshot:next,report}=await illustrated.run('physical_import',{revision,config});
       onImported(next,report);
     }else{
       const current=await bridge<Row>('preparation_load');
       const result=await bridge<Row>('batch_stage',{...source,flags,revision,project_uid:snapshot.state.project.project_uid,
         appearance_scope:scope,batch_entities:!game&&checked?[...checked]:undefined,preparation_revision:current.revision});
       if(!result.staged)throw Error(t('没有可添加的新型号')+' · '+t('已跳过重复')+' '+result.duplicates+' · '+t('已排除')+' '+result.excluded);
       staged?.(result);
     }
     onClose();
   }catch(e){setError(localizeMessage(e instanceof Error?e.message:String(e)));}
   finally{setScanning(false);setBusy(false);onScanning(false);}
 }
 const bridge=useProjectBridge();
 function update(path:string){setFolder(path);reset();}
 async function read(folder:string){
   update(folder);setChecked(new Set());setBusy(true);
   const requested=sourceRevision.current;
   try{
     const r=await bridge<Row>('scene_inspect',{revision,catalogue:folder,catalogue_files:files});
     if(requested!==sourceRevision.current)return;
     list(r.entities);setChecked(new Set(one?r.entities.slice(0,1):r.entities));pick(r.entities[0]||'');
     notify(r.entities.length?r.warnings.join(' · '):t('未找到可预览的实体，请检查来源和依赖。'));
   }catch(e){if(requested===sourceRevision.current)notify(String(e));}finally{setBusy(false);}
 }
 return <>
  <DialogContent><fieldset className="scene-layout scene-sources" disabled={busy}>
    <div className="mode-segments import-sources">{[['folder','目录 / ZIP'],['files','指定文件'],['game','游戏本体']].map(([key,label])=>
     <button key={key} aria-pressed={mode===key} className={mode===key?'active':''} onClick={()=>{if(key!==mode){setMode(key);update('');}}}>{t(label)}</button>)}</div>

   <div className="scene-left">
    <strong>{t('选择模型来源')}</strong>
    {game?<GameLibrary root={snapshot.state.project.game_root||''} disabled={busy}
      onPick={item=>{update(item.source);pick(item.entity);}}/>:<>
     {mode==='files'?<>
      <Field label={t('必要文件路径（每行一个）')}><textarea rows={5} value={fileText} onChange={e=>{reset();setFileText(e.target.value);}}/></Field>
      <Button disabled={!window.physicalFiles} onClick={async()=>{
       const chosen=await window.physicalFiles?.choose('resources');
       if(chosen?.length){reset();setFileText([...new Set([...files,...chosen])].join('\n'));}
      }}>{t('选择多个文件')}</Button>
     </>:<>
      <PathField label={t('Mod 目录或 ZIP')} required directory value={folder} onChange={update}/>
      <Button disabled={!window.physicalFiles} onClick={async()=>{
        const path=await window.physicalFiles?.choose('archive');
        if(path?.[0])update(path[0]);
      }}>{t('选择 ZIP 来源')}</Button>
     </>}
     <Button disabled={!input||busy} onClick={()=>read(folder)}>{busy&&!scanning?<Spinner size="tiny"/>:t('读取实体列表')}</Button>
    </>}
    {!!entities.length&&checked&&<section className="batch-entities" aria-label={t('选择导入实体')}>
      <header>
        {one?<strong>{t("仅选一个型号")}</strong>:<label><input type="checkbox" data-batch-all checked={checked.size===entities.length}
          ref={box=>{if(box)box.indeterminate=checked.size>0&&checked.size<entities.length;}}
          onChange={e=>setChecked(new Set(e.target.checked?entities:[]))}/>{t('全选')}</label>}
        <small aria-live="polite">{t('已勾选 {0} / {1}',checked.size,entities.length)}</small>
      </header>
      <div className="batch-entity-list">
        {entities.map(id=><div key={id} data-current={id===entity}>
          <input type={one?"radio":"checkbox"} checked={checked.has(id)} aria-label={id} onChange={()=>{if(one){pick(id);setChecked(new Set([id]));}else toggle(id);}}/>
          <button type="button" aria-pressed={id===entity} title={id} onClick={()=>{pick(id);if(one)setChecked(new Set([id]));}}>{id}</button>
        </div>)}
      </div>
    </section>}
    {!!message&&<small role="status">{message}</small>}
    {!game&&<details><summary>{one?t('来源依赖'):<>{t('来源依赖与提取范围')} · {scope==='all'?t('全部登记（含官方模型）'):scope==='new'?t('仅新增外观'):t('排除使用原版或 DLC 网格的模型')}</>}</summary>
     <div className="scene-left">
       {deps.map((p,i)=><div key={i}><PathField directory label={t('依赖 {0}',i+1)} value={p}
        onChange={v=>setDeps(deps.map((old,n)=>n===i?v:old))}/>
        <Button onClick={()=>setDeps(deps.filter((_,n)=>i!==n))}>{t('移除依赖')}</Button></div>)}
       <div className="scene-row"><Button onClick={()=>setDeps([...deps,''])}>{t('添加依赖目录')}</Button>
        <Button disabled={!window.physicalFiles} onClick={async()=>{
         const paths=await window.physicalFiles?.choose('archive');
         if(paths?.[0])setDeps([...deps,paths[0]]);
        }}>{t('添加 ZIP 依赖')}</Button></div>
       {!one&&<Field label={t('模型提取范围')}><Select value={scope} onChange={e=>setScope(e.target.value)}>
        <option value="new">{t('仅新增外观')}</option>
        <option value="strict">{t('排除使用原版或 DLC 网格的模型')}</option>
        <option value="all">{t('全部登记（含官方模型）')}</option>
       </Select></Field>}
     </div></details>}
    {!one&&<div className="import-flag-option"><FlagButton importing pressed={flags} disabled={busy} toggle={()=>setFlags(v=>!v)}/>
     <small>{t('仅在预览时显示来源国旗，导出时单独选择')}</small></div>}
    <small>{one?t('只更换当前型号的物理资源，保留名称、家族和定位。'):game?t('仅导入所选游戏实体。'):checked?t('点击名称预览，勾选要导入的实体。所需挂件随主体导入。'):t('扫描后可在批量导入页勾选和编辑。')}</small>
    {error&&<div className="validation" role="alert">{error}</div>}
   </div>
   <div className="scene-right batch-preview"><strong>{t('主体预览 · 静态姿态')}</strong>
     {entity&&<small title={entity}>{!one&&flags&&<CatalogueFlag entity={entity} project={snapshot.state.project}/>} {entity}</small>}
     {active&&entity?<AssetPreview state={snapshot.state} model={model||{model_uid:'catalogue'}} draft={{kind:'catalogue',entity,folder,files,dependency_roots:game?[]:deps.filter(Boolean)}}/>:
      <div className="scene-placeholder">{t('选择目录、ZIP、文件组或游戏实体来预览。')}</div>}
   </div>
  </fieldset></DialogContent>
  <DialogActions><Button disabled={busy} onClick={onClose}>{t('取消')}</Button>
   {scanning&&<Spinner size="small" label={illustrated.progress||t('正在扫描…')}/>}
   <Button appearance="primary" disabled={!canSubmit} data-open-batch={!one||undefined} data-link-entity={one||undefined} onClick={()=>void submit()}>{one?t('关联到当前型号'):t('扫描到草稿')}</Button>
  </DialogActions>
 </>;
}

function CatalogueFlag({entity,project}:{entity:string;project:Record<string,any>}){
 const tag=/^([A-Z][A-Z0-9]{2})_/.exec(entity)?.[1];
 const image=tag&&tag!=='GEN'?countryInfo(tag,project).image:undefined;
 return image&&image!==unknownFlag?<img data-catalogue-flag width={24} alt={tag} src={image}/>:
  <span>{uiLanguage()==='en'?'Unknown origin':'来源国未知'}</span>;
}
