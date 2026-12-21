import {hostMarks} from './hostCatalog';
import {t} from './i18n';
import CodeName from './CodeName';
import {branchOrder,branchLabel} from './classificationOrder';
import {positionCatalogue,type PositionMode} from './positionCatalog';
import type {State} from './api';
export default function PositionNavigation({state,mode,value,onChange}:{state:State;mode:PositionMode;value:string;onChange:(v:string)=>void}){
 const categories=positionCatalogue(state,mode),marks=hostMarks(state,mode==='game');
 return <><button className={value==='all'?'tree-selected':''} onClick={()=>onChange('all')}><CodeName code="ALL" name={t("全部军种")}/></button>{branchOrder(state.project).map(branch=><div key={branch}><div className="nav-branch-divider" role="heading" aria-level={3}>{t(branchLabel(branch,state.project))}</div>{categories.filter(c=>c.branch===branch).map(c=><button key={c.code} className={`branch-block ${value===branch+'/'+c.code?'tree-selected':''}`} onClick={()=>onChange(branch+'/'+c.code)}><CodeName level="I" badge={marks.get(c.code)} code={c.code} name={c.name}/></button>)}</div>)}</>;
}
