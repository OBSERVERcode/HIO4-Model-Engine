import {Button,Dialog,DialogSurface,DialogBody,DialogTitle,DialogContent,DialogActions} from '@fluentui/react-components';
import {t,uiName} from './i18n';
import type {State,Row} from './api';

export type DeleteTarget={kind:'model'|'family';row:Row;revision:number};

export default function DeleteModelDialog({target,state,close,confirm}:{
 target:DeleteTarget;state:State;close:()=>void;confirm:()=>void;
}){
 const {row,kind}=target;
 const family=kind==='family';
 const members=state.models.filter(m=>!m.deleted&&(family?m.family_uid===row.family_uid:m.model_uid===row.model_uid));
 const ids=new Set(members.map(m=>m.model_uid));
 const tags=[...new Set(state.deployments.filter(d=>ids.has(d.model_uid)&&!d.deleted).map(d=>d.game_tag))];
 const name=uiName(row)||row.source_entity||row.family_uid;
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open)close()}}>
  <DialogSurface className="dialog-compact" data-confirm-removal>
   <DialogBody>
    <DialogTitle>{family?t("确认删除家族？"):t("确认清除型号？")}</DialogTitle>
    <DialogContent>
     <strong style={{overflowWrap:'anywhere'}}>{name}</strong>
     {!family&&row.source_entity&&name!==row.source_entity&&<div style={{overflowWrap:'anywhere'}}>{row.source_entity}</div>}
     {family&&<p>{t("将同时移除家族中的 {0} 个型号。",members.length)}</p>}
     {!!tags.length&&<p>{t("涉及使用国家：{0}",tags.join(' · '))}</p>}
     <p>{t("仅从当前项目移除，保留原始模型文件。可用 Ctrl+Z 撤销。")}</p>
    </DialogContent>
    <DialogActions>
     <Button data-cancel-removal onClick={close}>{t("取消")}</Button>
     <Button data-accept-removal appearance="primary" onClick={confirm}>{family?t("删除家族"):t("清除型号")}</Button>
    </DialogActions>
   </DialogBody>
  </DialogSurface>
 </Dialog>
}
