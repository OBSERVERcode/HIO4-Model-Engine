import {t} from './i18n';
import {displayLabel} from './displayCodes';
import CodeName from './CodeName';
import {useDisclosure} from './DisclosureSettings';
import PositionRow from './PositionRow';
import {useState} from 'react';
import {Button} from '@fluentui/react-components';
import {ChevronDown16Regular,ChevronRight16Regular,Edit20Regular} from '@fluentui/react-icons';
import {DragDropProvider,DragOverlay} from '@dnd-kit/react';
import {useSortable,isSortableOperation} from '@dnd-kit/react/sortable';
import {move} from '@dnd-kit/helpers';
import type {Row} from './api';
type SeriesProps={
 group:Row;open:boolean;onToggle:()=>void;selected?:string|null;onSelect:(r:Row)=>void;
 onEdit?:()=>void;disabled:boolean;dragging:boolean;index:number;
};
function SeriesContent({group,open,onToggle,selected,onSelect,onEdit,dragging,grip}:SeriesProps & {grip?:React.ReactNode}){
 return <><div className="series-heading">{grip}<button className="category-heading" aria-expanded={open&&!dragging} onClick={onToggle}>{open?<ChevronDown16Regular/>:<ChevronRight16Regular/>}<strong><CodeName level="II" code={group.mid.code} name={group.mid.name} badge={group.badge}/></strong><span>{group.found.length}{" "}{t("个定位")}</span></button>{onEdit&&<Button appearance="subtle" icon={<Edit20Regular/>} aria-label={t("编辑系列 {0}", group.mid.name)} onClick={onEdit}/>}</div><div className={`major-descendants ${open&&!dragging?'is-open':''}`} inert={!open||dragging}><div><div className="position-children">{group.found.map((r:Row)=><PositionRow special={r.special} badge={r.badge} key={r.id} label={r.label} locked={r.locked} selected={r.id===selected} description={r.description} onClick={()=>onSelect(r)}/>)}</div></div></div></>;
}
function SortableSeries(props:SeriesProps){
 const {group,index,disabled}=props;
 const {ref,handleRef,isDragSource}=useSortable({id:group.key,index,group:group.major,type:group.major,accept:group.major,disabled,transition:{duration:280,easing:'cubic-bezier(.16,1,.3,1)'}});
 return <section ref={ref} className={isDragSource?'category-section position-drag-source':'category-section'} data-series-key={group.key}>
   <SeriesContent {...props} grip={<button ref={handleRef} className="order-grip" aria-label={t("拖动 {0}",group.mid.name)} disabled={disabled}>⠿</button>}/>
 </section>;
}
function StaticSeries(props:SeriesProps){
 return <section className="category-section" data-series-key={props.group.key}><SeriesContent {...props}/></section>;
}
export default function PositionTree({categories,rows,filter,search,selected,onSelect,onEditMiddle,onReorder}:{categories:Row[];rows:Row[];filter:string;search:string;selected?:string|null;onSelect:(r:Row)=>void;onEditMiddle?:(major:string,mid:Row)=>void;onReorder?:(major:string,keys:string[])=>Promise<void>}){
 const disclosure=useDisclosure();const query=search.trim().toLowerCase(),[branch,major]=filter.split('/');const [active,setActive]=useState<string|null>(null),[busy,setBusy]=useState(false);
 const matches=(s:string)=>!query||s.toLowerCase().includes(query)||displayLabel(s).toLowerCase().includes(query);
 const groups=categories.filter(c=>filter==='all'||(c.branch===branch&&(!major||c.code===major))).flatMap(c=>(c.children||[]).map((mid:Row)=>{
 const members=rows.filter(r=>r.major===c.code&&r.middle===mid.key);
 const badge=members.find(r=>r.badge)?.badge;
 const found=members.filter(r=>(matches(`${c.code} ${c.name} ${mid.code} ${mid.name}`)||matches(`${r.label} ${r.searchText||''}`)));
 return {key:c.code+'/'+mid.key,major:c.code,mid,found,badge};})).filter(g=>!query||g.found.length);
 const Series=onReorder?SortableSeries:StaticSeries;
 const tree=<div className="hierarchy position-hierarchy" aria-label={t("分级定位列表")}>{groups.map(group=><Series key={group.key} group={group} index={onReorder?groups.filter(g=>g.major===group.major).findIndex(g=>g.key===group.key):0} open={!!query||disclosure.isOpen(group.key)} onToggle={()=>disclosure.toggle(group.key)} selected={selected} onSelect={onSelect} onEdit={onEditMiddle&&!group.mid.readOnly?()=>onEditMiddle(group.major,group.mid):undefined} disabled={busy||!!query||!onReorder} dragging={active===group.key}/>)}</div>;
 if(!onReorder)return tree;
 return <DragDropProvider onDragStart={e=>setActive(String(e.operation.source?.id))} onDragEnd={async e=>{setActive(null);if(e.canceled||!e.operation.target||!onReorder||!isSortableOperation(e.operation))return;const major=String(e.operation.source!.group);const keys=groups.filter(g=>g.major===major).map(g=>g.key);const next=move(keys,e);if(keys.join()===next.join())return;setBusy(true);try{await onReorder(major,next.map(k=>k.slice(major.length+1)));}finally{setBusy(false);}}}>{tree}<DragOverlay>{source=>{const g=groups.find(g=>g.key===String(source.id));return g?<div className="order-row classification-drag-overlay"><span className="order-grip">⠿</span><strong><CodeName level="II" code={g.mid.code} name={g.mid.name}/></strong></div>:null;}}</DragOverlay></DragDropProvider>;
}
