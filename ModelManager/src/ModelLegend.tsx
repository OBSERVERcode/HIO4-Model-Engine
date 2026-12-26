import {useContext,useId} from 'react';
import {ProjectActive,type Row} from './api';
import {t} from './i18n';
import {tentative,conflict} from './classificationReview';
import {batchIcons} from './preparationView';
import {SpecialProjectIcon} from './SpecialProjectMark';
import {hostMarkText} from './HostBadge';
import './modelLegend.css';

const marks={
 tentative:['暂定分类','已按建议归类，待确认现实定位。'],
 conflict:['分类冲突','分类依据不一致，请核对定位或来源国。'],
 icon:['图标待确认','暂无关联图标，可稍后补充。'],
 inactive:['型号未生效','型号未启用、当前宿主未映射或海军通用池未启用。'],
 resource:['资源未就绪','模型资源未解析完整，请检查缺件和挂接。'],
 host:hostMarkText,
 special:['特殊项目','该定位或型号关联特殊项目。']
};
type Kind=keyof typeof marks;

function mark(kind:Kind,sample=false){
 const [label,detail]=marks[kind];
 const props=sample?{'aria-hidden':true}:
   {role:'img','aria-label':t(label),title:t(label)+' · '+t(detail),'data-model-mark':kind};
 switch(kind){
  case 'tentative':return <span {...props} className="mark-tentative">◆</span>;
  case 'conflict':return <span {...props} className="mark-conflict">!</span>;
  case 'host':return <span className="position-host-badge"/>;
  case 'special':return <SpecialProjectIcon/>;
  default:return <span {...props} className={kind==='icon'?'pending-icon-dot':'pending-icon-dot disabled-model-dot'}/>;
 }
}

type ProjectChecks={pending:(m:Row)=>boolean;inactive:(m:Row)=>boolean};
const batchPending=(m:Row)=>!m.deleted&&!batchIcons(m).length;
const unresolved=(m:Row)=>!m.deleted&&m.source_inventory?.status!=='resolved';

export function modelMarks(items:Row[],project?:ProjectChecks){
 return <>{items.some(tentative)&&mark('tentative')}
   {items.some(conflict)&&mark('conflict')}
   {items.some(project?.pending??batchPending)&&mark('icon')}
   {items.some(project?.inactive??unresolved)&&mark(project?'inactive':'resource')}</>;
}

export function ModelLegend({batch=false}:{batch?:boolean}){
 const id=useId(),active=useContext(ProjectActive);
 const kinds:Kind[]=['tentative','conflict','icon',batch?'resource':'inactive','host','special'];
 return <div className="model-name-heading">{t('单位名称')}
  <button type="button" className="legend-trigger" popoverTarget={id}>{t('图例')}</button>
  {active&&<div className="model-legend" id={id} popover="auto" role="region" aria-label={t('图例')}>
   <header>{batch?t('批量导入'):t('模型管理')} · {t('图例')}
    <button type="button" popoverTarget={id} popoverTargetAction="hide" aria-label={t('关闭')}>×</button>
   </header>
   {kinds.map(kind=><div className="legend-line" key={kind} data-legend={kind}>
     <span aria-hidden="true">{mark(kind,true)}</span><b>{t(marks[kind][0])}</b><span>{t(marks[kind][1])}</span>
   </div>)}
   <footer>{t('分组标记表示组内至少一项符合。多个标记可来自不同型号。')}
    <div>{t('项目标签上的小圆点表示有未保存的修改。')}</div>
   </footer>
  </div>}
 </div>;
}
