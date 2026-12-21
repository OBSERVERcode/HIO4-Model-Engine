import {useState} from 'react';
import {Button} from '@fluentui/react-components';
import {useUiLanguage} from './i18n';
import {type Row} from './api';

export function ResourceReview({report,locked,onOpen}:{report:Row;locked:boolean;onOpen:(uid:string)=>void}){
 const en=useUiLanguage()==='en';
 const labels:Record<string,string>=en?
   {source:'Missing source',dependency:'Missing dependency',blocked:'Broken model',texture:'Missing texture',icon:'Missing icon',conflict:'Conflict',override:'Override',masked:'Masked',changed:'Changed',unknown:'Unverified',same:'Identical'}:
   {source:'来源断开',dependency:'缺少依赖',blocked:'模型阻断',texture:'缺材质贴图',icon:'图标异常',conflict:'冲突',override:'覆盖',masked:'目录屏蔽',changed:'内容变更',unknown:'未核实',same:'内容相同'};
 const [kind,filter]=useState('');
 const [text,search]=useState('');
 const [page,setPage]=useState(0);
 const term=text.trim().toLowerCase();
 const rows=report.rows.filter((r:Row)=>(!kind||kind===r.kind)&&[r.name,r.path,r.detail,r.uid].join(' ').toLowerCase().includes(term));
 const size=12;
 return <section className="export-review" data-resource-report>
  <strong>{en?'Models checked':'已检查型号'} · {report.total}</strong>
  <p>{en?'Import layers run from low to high. Unordered records have no assumed winner. Recheck after reconnecting.':'按各型号导入时的依赖顺序从低层读到高层。项目登记没有顺序时不推断胜者。重新连接来源后请再诊断。'}</p>
  <div className="export-tools">
   {['',...Object.keys(labels).filter(k=>report.counts[k])].map(k=><Button key={k} size="small"
    aria-pressed={kind===k} appearance={kind===k?'primary':'secondary'} onClick={()=>{filter(k);setPage(0)}}>
    {labels[k]||(en?'All':'全部')} · {k?report.counts[k]:report.rows.length}
   </Button>)}
   <input value={text} type="search" aria-label={en?'Search resources':'搜索资源'} placeholder={en?'Model or path':'型号或路径'}
     onChange={e=>{search(e.target.value);setPage(0)}}/>
  </div>
  {rows.slice(page*size,(page+1)*size).map((r:Row,i:number)=><div key={i} style={{padding:'8px 0',overflowWrap:'anywhere'}}>
   <strong>{labels[r.kind]} · {r.name||r.path}</strong>
   {r.uid&&<Button size="small" appearance="subtle" disabled={locked} onClick={()=>onOpen(r.uid)}>{en?'Edit source':'编辑源型号'}</Button>}
   {r.name&&<div>{r.path}</div>}<small>{r.detail}</small>
  </div>)}
  <div className="export-tools">
   <Button size="small" disabled={!page} onClick={()=>setPage(page-1)}>{en?'Previous':'上一页'}</Button>
   {rows.length?`${page+1} / ${Math.ceil(rows.length/size)}`:(en?'No matches':'当前没有记录')}
   <Button size="small" disabled={(page+1)*size>=rows.length} onClick={()=>setPage(page+1)}>{en?'Next':'下一页'}</Button>
  </div>
 </section>;
}
