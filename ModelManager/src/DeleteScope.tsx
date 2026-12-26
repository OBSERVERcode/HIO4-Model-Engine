import LoadingRing from './LoadingRing';
import {t} from './i18n';
import {useState} from 'react';
import {Button,Dialog,DialogSurface,DialogBody,DialogTitle,DialogContent,DialogActions} from '@fluentui/react-components';
import {Delete20Regular} from '@fluentui/react-icons';
import {useProjectBridge,type State,type Row} from './api';
import {useNoticeState} from './Notices';
export default function DeleteScope({state,scope,onSave,disabled=false,iconOnly=false,label='删除'}:{state:State;scope:Row;onSave:(s:State)=>Promise<void>;disabled?:boolean;iconOnly?:boolean;label?:string}){
 const bridge=useProjectBridge();
 const [preview,setPreview]=useState<{state:State;counts:Record<string,number>}|null>(null),[busy,setBusy]=useState(false),[,error]=useNoticeState('error');
 async function show(){setBusy(true);try{setPreview(await bridge('delete_preview',{scope,revision:state.project.revision}));}catch(e){error(String(e));}finally{setBusy(false);}}
 async function remove(){if(!preview)return;setBusy(true);try{await onSave(preview.state);setPreview(null);}catch(e){error(String(e));}finally{setBusy(false);}}
 return <><Button icon={busy?<LoadingRing/>:<Delete20Regular/>} aria-label={label} title={iconOnly?label:undefined} appearance={iconOnly?'subtle':'secondary'} disabled={disabled||busy} onClick={show}>{!iconOnly&&label}</Button><Dialog open={!!preview} onOpenChange={(_,d)=>{if(!d.open&&!busy)setPreview(null);}}><DialogSurface className="dialog-compact"><DialogBody><DialogTitle>{t("确认级联删除")}</DialogTitle><DialogContent>{t("将删除当前项目中的此项及其全部下属内容：")}{Object.entries(preview?.counts||{}).map(([k,v])=>`${k} ${v}`).join('，')}{t("。关联部署一并移除。共享物理文件和全局国家定义保留。")}</DialogContent><DialogActions><Button disabled={busy} onClick={()=>setPreview(null)}>{t("取消")}</Button><Button appearance="primary" disabled={busy} onClick={remove}>{t("确认删除全部下属内容")}</Button></DialogActions></DialogBody></DialogSurface></Dialog></>;
}
