import {useState} from 'react';
import {Button,Dialog,DialogBody,DialogSurface,DialogContent,DialogActions,DialogTitle,Spinner} from '@fluentui/react-components';
import {Flag16Filled,Flag16Regular} from '@fluentui/react-icons';
import {t} from './i18n';
import {useProjectId,type State} from './api';
import {renderBatch} from './RenderedIcons';

export function FlagButton({pressed,disabled,toggle,importing=false}:{
 pressed:boolean;disabled?:boolean;toggle:()=>void;importing?:boolean
}){
 return <button type="button" className="icon-flag-button" aria-pressed={pressed} disabled={disabled}
   data-import-flags={importing||undefined} data-icon-flags={!importing||undefined}
   title={t('仅在预览时显示来源国旗，导出时单独选择')} onClick={toggle}>
   {pressed?<Flag16Filled/>:<Flag16Regular/>}{t('国旗')}
 </button>;
}

export default function IconOptions({state,disabled,commit}:{state:State;disabled:boolean;commit:(state:State)=>Promise<void>}){
 const project=useProjectId();
 const [task,setTask]=useState<AbortController>();
 const [progress,setProgress]=useState('');
 const [errors,setErrors]=useState<string[]>([]);
 const missing=state.models.filter(m=>!m.deleted&&!m.side_icon_png&&(m.source_recipe||m.appearance_uid||m.reuse_model_uid));
 async function fill(){
   const controller=new AbortController();
   setTask(controller);setErrors([]);
   try{
     const {images,failed}=await renderBatch(state,project,missing.map(m=>m.model_uid),controller.signal,
       done=>setProgress(t('生成侧视图 {0}/{1}',done,missing.length)),'import');
     setErrors([...failed]);
     if(!Object.keys(images).length)return;
     setProgress(t('正在保存型号与图标…'));setTask(undefined);
     const models=state.models.map(m=>{
       const png=images[m.model_uid];
       if(!png)return m;
       const next:typeof m={...m,side_icon_png:png};
       // Early generated side views were bound as DDS overrides. Retain the
       // linked resource as fallback, but let the new normal/high pair take over.
       if(m.game_card?.icon&&state.icons.some(i=>i.icon_uid===m.game_card.icon&&i.model_uid===m.model_uid&&i.origin?.kind==='model_side_view')){
          next.game_card={...m.game_card};delete next.game_card.icon;
       }
       return next;
     });
     await commit({...state,models});
   }catch(e){if(!controller.signal.aborted)setErrors([String(e)]);}
   finally{setTask(undefined);setProgress('');}
 }
 return <>
   {!!missing.length&&<Button size="small" appearance="subtle" data-fill-sides disabled={disabled}
     title={t('为当前项目补齐普通侧视图，保留已指定高模及手选图库图片')} onClick={()=>void fill()}>{t('补齐侧视图')} ({missing.length})</Button>}
   <FlagButton pressed={!!state.project.icon_flags} disabled={disabled}
     toggle={()=>void commit({...state,project:{...state.project,icon_flags:!state.project.icon_flags}})}/>
   <Dialog open={!!progress||!!errors.length} onOpenChange={(_,d)=>{if(!d.open&&!progress)setErrors([])}}>
     <DialogSurface className="dialog-compact"><DialogBody>
       <DialogTitle>{t('补齐侧视图')}</DialogTitle>
       <DialogContent>{progress?<Spinner size="small" label={progress}/>:errors.map((msg,i)=><p key={i}>{msg}</p>)}</DialogContent>
       <DialogActions>{progress?<Button disabled={!task} onClick={()=>task?.abort()}>{t('取消')}</Button>:<Button onClick={()=>setErrors([])}>{t('关闭')}</Button>}</DialogActions>
     </DialogBody></DialogSurface>
   </Dialog>
 </>;
}
