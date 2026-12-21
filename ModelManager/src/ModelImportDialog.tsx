import {useState} from 'react';
import {Button,Dialog,DialogSurface,DialogBody,DialogTitle,DialogContent,DialogActions,Field,Spinner} from '@fluentui/react-components';
import GameLibrary from './GameLibrary';
import SceneDialog from './SceneDialog';
import DeclarationPanel from './DeclarationPanel';
import IconPanel from './IconImportDialog';
import PathField from './PathField';
import Select from './SearchSelect';
import AssetPreview from './AssetPreview';
import {useProjectBridge,type Snapshot,type Row} from './api';
import {t} from './i18n';
import './scene.css';

const sections={scene:'模型与组合',declaration:'声明与复用',icon:'装备图标',batch:'批量导入'};
type Tab=keyof typeof sections;
type Props={model?:Row;snapshot:Snapshot;revision:number;open:boolean;onClose:()=>void;
 onImported:(s:Snapshot,r:Row)=>void;initial?:Tab;onBatch:(source?:Row)=>void;iconOnly?:boolean};
export type ImportPane=Omit<Props,'model'|'open'>&{model:Row;active:boolean;busy:boolean;setBusy:(b:boolean)=>void};

export default function ModelImportDialog(props:Props){
 if(!props.open||!props.model)return null;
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
    <span title={t("切换页面保留草稿，确认时只保存当前页")}>{t('导入与自由组合')} · {model.name_zh||model.name_en}</span>
    <div className="mode-segments" role="group" aria-label={t('导入类型')}>
     {(Object.keys(sections) as Tab[]).map(key=><button type="button" key={key} data-import-pane={key}
       className={tab===key?'active':''} aria-pressed={tab===key} disabled={busy||!!props.iconOnly&&key!=='icon'}
       onClick={()=>go(key)}>{t(sections[key])}</button>)}
    </div>
   </div></DialogTitle>
   {visited.map(key=><div key={key} className="import-pane" data-pane={key} hidden={tab!==key}>
     {key==='scene'?<SceneDialog {...pane(key)} transfer={transfer} consume={()=>setTransfer(undefined)}/>:
      key==='declaration'?<DeclarationPanel {...pane(key)} toScene={result=>{setTransfer(result);go('scene');}}/>:
      key==='icon'?<IconPanel {...pane(key)}/>:<BatchPane {...pane(key)}/>}
   </div>)}
  </DialogBody></DialogSurface>
 </Dialog>;
}

function BatchPane({onClose,onBatch,busy,setBusy,model,snapshot,revision,active}:ImportPane){
 const [folder,setFolder]=useState(''),[entities,list]=useState<string[]>([]),[entity,pick]=useState('');
 const [message,notify]=useState(''),[mode,setMode]=useState('folder'),[fileText,setFileText]=useState('');
 const files=mode==='files'?fileText.split(/\r?\n/).map(x=>x.trim()).filter(Boolean):[];
 const game=mode==='game';
 const input=mode==='files'?files.length>0:!!folder;
 function reset(){list([]);pick('');notify('');}
 const bridge=useProjectBridge();
 function update(path:string){setFolder(path);reset();}
 async function read(folder:string){
   update(folder);setBusy(true);
   try{
     const r=await bridge<Row>('scene_inspect',{revision,catalogue:folder,catalogue_files:files});
     list(r.entities);pick(r.entities[0]||'');
     notify(r.entities.length?r.warnings.join(' · '):t('未找到可直接预览的实体，可继续在预备区检查来源和依赖。'));
   }catch(e){notify(String(e));}finally{setBusy(false);}
 }
 return <>
  <DialogContent><fieldset className="scene-layout" disabled={busy}>
   <div className="scene-left">
    <strong>{t('批量解析 Mod')}</strong>
    <div className="mode-segments">{[['folder','目录 / ZIP'],['files','指定文件'],['game','游戏本体']].map(([key,label])=>
     <button key={key} className={mode===key?'active':''} onClick={()=>{if(key!==mode){setMode(key);update('');}}}>{t(label)}</button>)}</div>
    {game?<GameLibrary root={snapshot.state.project.game_root||''} disabled={busy}
      onPick={item=>{update(item.source);pick(item.entity);}}/>:<>
     {mode==='files'?<>
      <Field label={t('必要文件路径（每行一个）')}><textarea rows={5} value={fileText} onChange={e=>{reset();setFileText(e.target.value);}}/></Field>
      <Button disabled={!window.physicalFiles} onClick={async()=>{
       const chosen=await window.physicalFiles?.choose('resources');
       if(chosen?.length){reset();setFileText([...new Set([...files,...chosen])].join('\n'));}
      }}>{t('选择多个文件')}</Button>
     </>:<>
      <PathField label={t('Mod 目录或 ZIP')} required directory value={folder} onChange={update} onPick={read}/>
      <Button disabled={!window.physicalFiles} onClick={async()=>{
        const path=await window.physicalFiles?.choose('archive');
        if(path?.[0])void read(path[0]);
      }}>{t('选择 ZIP 来源')}</Button>
     </>}
     <Button disabled={!input||busy} onClick={()=>read(folder)}>{busy?<Spinner size="tiny"/>:t('读取实体列表')}</Button>
    </>}
    {!!entities.length&&<Field label={t('选择预览实体')+' · '+entities.length}><Select value={entity} onChange={e=>pick(e.target.value)}>
      {entities.map(id=><option key={id} value={id}>{id}</option>)}
    </Select></Field>}
    {!!message&&<small role="status">{message}</small>}
    <small>{t('这里只预览所选实体。继续后在独立预备区补充依赖、扫描去重、勾选并合并，不会替换当前型号。')}</small>
   </div>
   <div className="scene-right"><strong>{t('主体预览 · 静态姿态')}</strong>
     {active&&entity?<AssetPreview state={snapshot.state} model={model} draft={{kind:'catalogue',entity,folder,files}}/>:
      <div className="scene-placeholder">{t('选择目录、ZIP、文件组或游戏实体来预览。')}</div>}
     <small>{entity}</small>
   </div>
  </fieldset></DialogContent>
  <DialogActions><Button disabled={busy} onClick={onClose}>{t('取消')}</Button>
   <Button appearance="primary" disabled={busy||game&&!entity} data-open-batch onClick={()=>{onBatch(input?{source_folder:folder,source_files:files,game_entity:game?entity:undefined}:undefined);onClose();}}>{t('进入批量预备区')}</Button>
  </DialogActions>
 </>;
}
