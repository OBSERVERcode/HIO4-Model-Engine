import {useState} from 'react';
import {Button,Checkbox,Dialog,DialogActions,DialogBody,DialogContent,DialogSurface,DialogTitle,Field,Input} from '@fluentui/react-components';
import {clone,type Row,type Snapshot,type State} from './api';
import {t} from './i18n';
import {realityRolesFor,realityRoleLabel} from './realityRoles';
import {gamePositions} from './gamePositions';
import {modelRoutes} from './hostCatalog';
import Select from './SearchSelect';
import './draft.css';

export type ImportPage={scan:(mode?:string)=>void;saved:()=>void;exit:()=>void;summary?:Row;grid:boolean;setGrid:(v:boolean)=>void;imported:(next:Snapshot,report:Row)=>void};
type Tools={
 chosen:number;unitCount:number;hiddenCount:number;busy:boolean;dirty:boolean;keep:boolean;copyAssets:boolean;
 setKeep:(v:boolean)=>void;setCopyAssets:(v:boolean)=>void;
 select:()=>void;invert:()=>void;clear:()=>void;bulk:()=>void;commit:()=>void;save:()=>void;cancel:()=>void;
};
export function DraftTools(p:Tools){
 const [more,toggle]=useState(false);
 return <div className="draft-tools">
   <strong>{t('已选')} {p.chosen} / {p.unitCount}{p.hiddenCount>0&&<small> · {t('筛选外 {0}',p.hiddenCount)}</small>}</strong>
   <Button size="small" disabled={p.busy} data-filter-all onClick={p.select}>{t('全选筛选结果')}</Button>
   <Button size="small" disabled={p.busy} data-invert onClick={p.invert}>{t('反选')}</Button>
   <Button size="small" disabled={p.busy||!p.chosen} data-unpick onClick={p.clear}>{t('取消全选')}</Button>
   <Button size="small" disabled={p.busy||!p.chosen} data-bulk-edit onClick={p.bulk}>{t('批量编辑')}</Button>
   <Button size="small" disabled={p.busy} onClick={()=>toggle(!more)}>{t('导入选项')}</Button>
   <div className="draft-submit">
    {p.dirty&&<Button size="small" disabled={p.busy} onClick={p.cancel}>{t('取消修改')}</Button>}
    <Button data-save-draft disabled={p.busy||!p.dirty} onClick={p.save}>{t('保存草稿')}</Button>
    <Button appearance="primary" data-commit-draft disabled={p.busy||!p.chosen} onClick={p.commit}>{t('导入所选')} ({p.chosen})</Button>
   </div>
   {more&&<Dialog open onOpenChange={(_,d)=>toggle(d.open)}><DialogSurface><DialogBody>
     <DialogTitle>{t('导入选项')}</DialogTitle><DialogContent><div className="asset-fields">
      <Checkbox checked={p.keep} label={t('维持定位')} onChange={(_,d)=>p.setKeep(!!d.checked)}/>
      <Field label={t('资源处理')}><Select value={p.copyAssets?'copy':'ref'} onChange={e=>p.setCopyAssets(e.target.value==='copy')}>
       <option value="ref">{t('引用原 Mod')}</option><option value="copy">{t('复制到项目资源库')}</option>
      </Select></Field>
     </div></DialogContent>
     <DialogActions><Button onClick={()=>toggle(false)}>{t('关闭')}</Button></DialogActions>
   </DialogBody></DialogSurface></Dialog>}
 </div>;
}

export function BulkEditor({state,close,apply}:{state:State;close:()=>void;apply:(s:State)=>void}){
 const [values,set]=useState<Row>({}),[overwrite,replace]=useState(false);
 const chosen=state.models.filter(m=>!m.deleted&&m.import_selected);
 const roles=realityRolesFor(state);
 const fields=[['author','作者'],['year','服役年份'],['series','系列名称'],['family','家族显示名称']];
 function change(k:string,v:string){set({...values,[k]:v});}
 const year=Number(values.year);
 function save(){
   const next=clone(state);
   const routes=gamePositions(next);
   const role=roles.find(r=>r.id===values.role);
   for(const m of next.models){
     if(m.deleted||!m.import_selected)continue;
     if(values.author?.trim()&&(overwrite||!m.author?.trim()))m.author=values.author.trim();
     if(values.recipient)m.recipient_tag=values.recipient;
     if(m.target_family_uid)continue;
     const f=m.pending_family;
     if(values.country)f.country_uid=values.country;
     if(year)f.first_service_year=year;
     if(values.series?.trim())Object.assign(f,{series_name:values.series.trim(),manual_series:true});
     if(values.family?.trim())f.series_family_label=values.family.trim();
     if(role){
       const matches=m.mapping_disabled?[]:modelRoutes(next,m,role.id,routes)??routes.filter(r=>(r.reality_roles||[r.reality_role]).includes(role.id));
       Object.assign(m,{role_origin:'manual',reality_role:role.id,reality_major:role.major,reality_group:role.group,
         additional_roles:(m.additional_roles||[]).filter((id:string)=>id!==role.id),route_uid:matches[0]?.route_uid||'',
         route_uids:matches.map(r=>r.route_uid),routes_unlocked:!!m.mapping_disabled,host_unmapped:!matches.length,
         major_class:role.major,subrange:role.subrange||role.group});
       Object.assign(f,{major_class:m.major_class,subrange:m.subrange});
     }
   }
   apply(next);
 }
 return <Dialog open onOpenChange={(_,d)=>{if(!d.open)close();}}><DialogSurface data-bulk-panel><DialogBody>
   <DialogTitle>{t('批量编辑')} · {chosen.length}</DialogTitle>
   <DialogContent><div className="asset-fields">
    <small>{t('仅更改已填字段，改型继承家族定位、系列与年份。')}</small>
    {fields.map(([key,label])=><Field key={key} label={t(label)}><Input type={key==='year'?'number':'text'} data-bulk-field={key} value={values[key]||''} onChange={(_,d)=>change(key,d.value)}/></Field>)}
    <Checkbox label={t('覆盖已有作者')} checked={overwrite} onChange={(_,d)=>replace(!!d.checked)}/>
    {[['country','来源国家'],['recipient','接收国家'],['role','现实定位']].map(([k,label])=><Field key={k} label={t(label)}>
     <Select value={values[k]||''} onChange={e=>change(k,e.target.value)}><option value="">{t('保持不变')}</option>
      {k==='role'?roles.map(r=><option key={r.id} value={r.id}>{r.code} · {realityRoleLabel(r)}</option>):state.countries.map(c=><option key={c.country_uid} value={k==='country'?c.country_uid:c.game_tag||c.source_tag}>{c.source_tag}</option>)}
     </Select></Field>)}
   </div></DialogContent>
   <DialogActions><Button onClick={close}>{t('取消')}</Button><Button appearance="primary" disabled={!Object.values(values).some(v=>v.trim())||!!values.year&&(!Number.isInteger(year)||year<1||year>9999)} data-apply-bulk onClick={save}>{t('应用到草稿')}</Button></DialogActions>
 </DialogBody></DialogSurface></Dialog>;
}
