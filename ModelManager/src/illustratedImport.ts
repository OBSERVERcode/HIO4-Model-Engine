import {bridge,useProjectId,type Row,type Snapshot} from './api';
import {renderBatch} from './RenderedIcons';
import {t} from './i18n';
import {useState} from 'react';

type ImportResult={snapshot:Snapshot;report:Row;renderImport?:{key:string;ids:string[]};added:number};
export function useIllustratedImport(){
 const project=useProjectId();
 const [progress,setProgress]=useState('');
 async function run(action:string,request:Row,flags?:boolean){
   const result=await bridge<ImportResult>(action,{...request,renderImport:true},project);
   const staged=result.renderImport;
   if(!staged)return result;
   const state=result.snapshot.state;
   const ids=action==='saved_models'?staged.ids.filter(uid=>!state.models.find(m=>m.model_uid===uid)?.side_icon_png):staged.ids;
   let submitted=false;
   try{
     const {images,failed}=await renderBatch(state,project,ids,new AbortController().signal,
       done=>setProgress(t('生成侧视图 {0}/{1}',done,ids.length)),'import',{importKey:staged.key});
     setProgress(t('正在保存型号与图标…'));
     submitted=true;
     result.snapshot=await bridge<Snapshot>('finish_icon_import',{key:staged.key,icons:images,flags},project);
     if(result.report){
       result.report.icon_count=Object.keys(images).length;
       result.report.icon_failures=failed;
       if(failed.length&&result.report.warnings)result.report.warnings.push(...failed);
     }
     return result;
   }finally{
     setProgress('');
     if(!submitted)await bridge('finish_icon_import',{key:staged.key,cancel:true},project).catch(()=>{});
   }
 }
 return {run,progress};
}
