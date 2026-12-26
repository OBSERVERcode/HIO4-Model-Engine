import {useMemo,useState} from 'react';
import {Button,Dialog,DialogSurface,DialogBody,DialogTitle,DialogContent,DialogActions,Field,Input} from '@fluentui/react-components';
import {Dismiss16Regular} from '@fluentui/react-icons';
import {t,localizeMessage,uiLanguage} from './i18n';
import type {Row,State} from './api';
import PhysicalLookup from './PhysicalLookup';

export function BatchSummary({report:r,state,locate,close,fill}:{report:Row;state:State;locate:(id:string)=>void;close:()=>void;fill?:(ids:string[])=>void}){
 const [open,setOpen]=useState(false);
 const added=useMemo(()=>{
   const ids=new Set<string>(r.model_ids);
   return state.models.filter(m=>ids.has(m.model_uid)&&!m.deleted);
 },[state.models,r.model_ids]);
 const unsigned=added.filter(m=>!m.author?.trim()).map(m=>m.model_uid);
 if(r.added?!added.length:r.revision!==state.project.revision)return null;
 return <div className="import-result" data-import-result>
   <strong role="status">{uiLanguage()==='en'&&r.added===1?'Added 1 model':t('已加入 {0} 型',r.added)}</strong>
   <span>{t('重复 {0} · 未分类 {1} · 未导入 {2}',r.duplicates,r.unclassified,r.blocked.length)}</span>
   {!!r.icon_failures?.length&&<span>{t('侧视图失败 {0}',r.icon_failures.length)}</span>}
   {unsigned.length>0&&<Button size="small" disabled={!fill} data-fill-authors onClick={()=>fill?.(unsigned)}>{t('补填本批作者')} ({unsigned.length})</Button>}
   <PhysicalLookup catalog={r.catalog} state={{...state,models:added}} locate={locate}/>
   <Button size="small" appearance="subtle" onClick={()=>setOpen(true)}>{t('导入报告')}</Button>
   <Button size="small" appearance="subtle" aria-label={t('关闭')} icon={<Dismiss16Regular/>} onClick={close}/>
   <Dialog open={open} onOpenChange={(_,d)=>setOpen(d.open)}>
    <DialogSurface className="dialog-compact"><DialogBody>
     <DialogTitle>{t('导入报告')}</DialogTitle>
     <DialogContent>
      <p>{t('扫描 {0} 型 · 新增 {1} · 重复 {2} · 未导入 {3}',r.scanned,r.added,r.duplicates,r.blocked.length)}</p>
      {r.icon_count!=null&&<p data-imported-icons>{t('已保存侧视图 {0} · 失败 {1}',r.icon_count,r.icon_failures.length)}</p>}
      {r.icon_failures?.map((msg:string,i:number)=><p key={i}>{msg}</p>)}
      <p>{t('合并登记 {0} · 排除官方外观 {1}',r.grouped,r.excluded)}</p>
      <p>{t('未分类 {0} · 当前宿主未映射 {1} · 未署名 {2}',r.unclassified,r.unmapped,r.unsigned)}</p>
      {r.catalog.entry_audit&&<details><summary>{t('导入链路')} · {r.catalog.entry_audit.chains.length}</summary>
       {r.catalog.entry_audit.chains.map((c:Row)=><div key={c.id}>{c.id} · {t(c.name)} · {c.models}</div>)}
      </details>}
      {!!r.dependencies.length&&<strong>{t('来源依赖待核对')}</strong>}
      {r.dependencies.map((d:Row,i:number)=><p key={i}>{d.name} · {d.status}</p>)}
      {!!r.blocked.length&&<strong>{t('请补齐资源后重新扫描')}</strong>}
      {r.blocked.map((m:Row,i:number)=><p key={i}>{m.entity} · {localizeMessage(m.reason)}</p>)}
      {r.added>0&&<small>{t('已加入工作副本，可整批撤销。按 Ctrl+S 保存项目。')}</small>}
     </DialogContent>
     <DialogActions><Button onClick={()=>setOpen(false)}>{t('关闭')}</Button></DialogActions>
    </DialogBody></DialogSurface>
   </Dialog>
 </div>;
}

export function AuthorDialog({count,close,apply}:{count:number;close:()=>void;apply:(author:string)=>Promise<void>}){
 const [author,setAuthor]=useState(''),[busy,setBusy]=useState(false);
 return <Dialog open onOpenChange={(_,d)=>{if(!busy&&!d.open)close();}}>
  <DialogSurface className="dialog-compact"><DialogBody>
   <DialogTitle>{t('批量填写作者')}</DialogTitle>
   <DialogContent><Field label={t('仅为选定范围内的 {0} 个未署名型号填写作者',count)}>
    <Input aria-label={t('批量作者')} disabled={busy} value={author} onChange={(_,d)=>setAuthor(d.value)}/>
   </Field></DialogContent>
   <DialogActions>
    <Button disabled={busy} onClick={close}>{t('取消')}</Button>
    <Button appearance="primary" disabled={busy||!count||!author.trim()} onClick={async()=>{
     setBusy(true);try{await apply(author.trim());}finally{setBusy(false);}
    }}>{t('应用')}</Button>
   </DialogActions>
  </DialogBody></DialogSurface>
 </Dialog>;
}
