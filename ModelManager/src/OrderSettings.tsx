import LoadingRing from './LoadingRing';
import {t as uiText} from './i18n';
import {usePanelHistory} from './ProjectHistory';
import SidebarResize,{CloseEditorIcon} from './SidebarResize';
import {useProjectId} from './api';
import {t} from './i18n';
import DeleteScope from './DeleteScope';
import {createPortal} from 'react-dom';
import {useEffect,useRef,useState,type ReactNode} from 'react';
import {DragDropProvider,DragOverlay,useDroppable} from '@dnd-kit/react';
import {useSortable} from '@dnd-kit/react/sortable';
import {move} from '@dnd-kit/helpers';
import {Button,Field,Input,Text} from '@fluentui/react-components';
import {Add20Regular,Edit20Regular,ChevronRight20Regular} from '@fluentui/react-icons';
import {useNoticeState} from './Notices';
import {useDisclosure} from './DisclosureSettings';
import CodeName from './CodeName';
import PositionCreatePanel from './PositionCreatePanel';
import {catalogue} from './catalog';
import {branchOrder,branchLabel} from './classificationOrder';
import {clone,type State,type Row} from './api';

type Groups=Record<string,string[]>;
const groupsFor=(state:State):Groups=>Object.fromEntries(branchOrder().map(b=>[b,catalogue(state.project).filter(c=>c.branch===b).map(c=>c.code)]));
function BranchGroup({id,label,children,onEdit,disabled}:{id:string;label:string;children:ReactNode;onEdit:()=>void;disabled:boolean}){
 const {ref,isDropTarget}=useDroppable({id,accept:'major',collisionPriority:-1,disabled});
 return <section ref={ref} className={`order-section branch-drop-zone ${isDropTarget?'order-drop-target':''}`} data-branch={id}>
 <div className="branch-divider"><strong>{label}</strong><Button appearance="subtle" size="small" icon={<Edit20Regular/>} aria-label={t("编辑 {0}", label)} onClick={onEdit} disabled={true}/></div>
 <div className="branch-major-list">{children}</div></section>;
}
function MajorCard({category,index,group,disabled,open,dragging,onToggle,onEdit}:{category:Row;index:number;group:string;disabled:boolean;open:boolean;dragging:boolean;onToggle:()=>void;onEdit:()=>void}){
 const {ref,handleRef,isDragSource}=useSortable({id:category.code,index,group,type:'major',accept:'major',disabled,transition:{duration:280,easing:'cubic-bezier(.16,1,.3,1)'}});
 return <div ref={ref} className={`major-sortable ${isDragSource?'major-drag-source':''}`} data-order-id={category.code} data-order-kind={group}>
 <div className="order-row"><button ref={handleRef} className="order-grip" aria-label={t("拖动 {0} {1}", category.code, t(category.name))} disabled={disabled}>⠿</button>
 <button className="major-disclosure" aria-expanded={open&&!dragging} onClick={onToggle}><ChevronRight20Regular/><strong><CodeName level="I" code={category.code} name={category.name}/></strong><small>{category.children?.length||0}</small></button>
 <Button appearance="subtle" icon={<Edit20Regular/>} aria-label={t("编辑 {0} {1}", category.code, t(category.name))} disabled={disabled||['I','V','T','A','H','S'].includes(category.code)} onClick={onEdit}/></div>
 <div className={`major-descendants ${open&&!dragging?'is-open':''}`} inert={!open||dragging}><div>{(category.children||[]).map((child:Row)=><div className="major-child" key={child.code}><CodeName code={child.code} name={child.name}/></div>)}</div></div>
 </div>;
}
export default function ClassificationOrder({state,onSave}:{state:State;onSave:(s:State)=>Promise<void>}){
 const projectId=useProjectId();
 const [adding,setAdding]=useState(false),[editing,setEditing]=useState<{kind:string;id:string;name:string}|null>(null);
 const [busy,setBusy]=useState(false),[,setError]=useNoticeState('error');
 const panelEdited=usePanelHistory(editing?'order/'+editing.kind+'/'+editing.id:null,editing,setEditing,busy);
 const [groups,setGroups]=useState<Groups>(()=>groupsFor(state)),groupsRef=useRef(groups),before=useRef(groups);
 const [active,setActive]=useState<string|null>(null),[overlayWidth,setOverlayWidth]=useState<number>();
 const disclosure=useDisclosure(),cats=catalogue(state.project),branches=branchOrder();
 const editorHost=document.getElementById('ordering-editor-host-'+projectId);
 const changeGroups=(value:Groups)=>{groupsRef.current=value;setGroups(value);};
 useEffect(()=>{if(!active&&!busy)changeGroups(groupsFor(state));},[state,active,busy]);
 async function saveName(){if(!editing)return;const name=editing.name.trim();if(!name){setError(uiText("请输入名称"));return;}const next=clone(state);const field=editing.kind==='branch'?'branch_labels':'major_labels';next.project[field]={...next.project[field],[editing.id]:name};setBusy(true);try{await onSave(next);setEditing(null);}catch(e){setError(String(e));}finally{setBusy(false);}}
 async function saveGroups(value:Groups){
  if(JSON.stringify(value)===JSON.stringify(before.current))return;
  const next=clone(state);
  next.project.classification_order={branches,majors:branches.flatMap(b=>value[b])};
  next.project.major_branches=Object.fromEntries(branches.flatMap(b=>value[b].map(code=>[code,b])));
  setBusy(true);try{await onSave(next);}catch(e){changeGroups(before.current);setError(String(e));}finally{setBusy(false);}
 }
 return <><div className="pagehead"><div><Text size={700} weight="semibold">{t("军种分类")}</Text><p>{t("拖动装备类别调整顺序或所属军种，下级分类一起移动。陆军、空军、海军顺序固定。")}</p></div><Button icon={<Add20Regular/>} disabled={busy||adding||!!editing||!!active} onClick={()=>setAdding(true)}>{t("新增装备类别")}</Button></div>
 <DragDropProvider onDragStart={event=>{
  before.current=groupsRef.current;setActive(String(event.operation.source?.id));
  const element=event.operation.source?.element;setOverlayWidth(element?.getBoundingClientRect().width);
 }} onDragOver={event=>changeGroups(move(groupsRef.current,event))} onDragEnd={event=>{
  const value=groupsRef.current;setActive(null);
  if(event.canceled||!event.operation.target){changeGroups(before.current);return;}
  void saveGroups(value);
 }}>
 {branches.map(b=><BranchGroup key={b} id={b} label={t(branchLabel(b,state.project))} disabled={busy||adding||!!editing} onEdit={()=>setEditing({kind:'branch',id:b,name:branchLabel(b,state.project)})}>
 {groups[b].map((code,index)=>{const category=cats.find(c=>c.code===code);return category&&<MajorCard key={code} category={category} index={index} group={b} disabled={busy||adding||!!editing} open={disclosure.isOpen(code)} dragging={active===code} onToggle={()=>disclosure.toggle(code,b)} onEdit={()=>setEditing({kind:b,id:code,name:category.name})}/>;})}
 {!groups[b].length&&<div className="empty-branch">{t("拖入装备类别")}</div>}
 </BranchGroup>)}
 <DragOverlay dropAnimation={{duration:280,easing:'cubic-bezier(.16,1,.3,1)'}}>{source=>{const category=cats.find(c=>c.code===String(source.id));return category?<div className="order-row classification-drag-overlay" style={{width:overlayWidth}}><span className="order-grip">⠿</span><strong><CodeName level="I" code={category.code} name={category.name}/></strong><small>{category.children?.length||0}{" "}{t("个装备系列")}</small><Edit20Regular/></div>:null;}}</DragOverlay>
 </DragDropProvider>
 {busy&&<Text><LoadingRing/> {t("保存中…")}</Text>}<p>{t("所属军种与顺序全局同步；定位映射、导入链路及单位编号保持不变。拖动时可按 Esc 取消。")}</p>{editorHost&&createPortal(<>{adding&&<PositionCreatePanel state={state} mode="game" filter="all" majorOnly onSave={onSave} onClose={()=>setAdding(false)}/>}{editing&&<div className="editor-shell is-open"><SidebarResize editor/><aside className="editor"><div className="editor-head"><strong>{editing.kind==='branch'?t("编辑军种"):t("编辑装备类别")}</strong><Button className="editor-toggle" appearance="subtle" icon={<CloseEditorIcon/>} aria-label={t("关闭分类编辑")} disabled={busy} onClick={()=>setEditing(null)}/></div><div className="editor-scroll asset-fields"><Field label={t("分类标识")}><Input readOnly value={editing.id}/></Field><Field label={t("名称")}><Input value={editing.name} onChange={(_,d)=>setEditing({...editing,name:d.value})}/></Field><Text size={200}>{t("名称全局同步；分类标识关联现有定位和编号，保持固定。")}</Text></div><div className="editor-foot">{editing.kind!=='branch'&&<DeleteScope state={state} scope={{kind:'major',id:editing.id}} disabled={'IVTAHS'.includes(editing.id)} onSave={async next=>{await onSave(next);setEditing(null);}}/>}<Button disabled={busy} onClick={()=>setEditing(null)}>{t("取消")}</Button><Button appearance="primary" disabled={busy} data-panel-save data-panel-edited={panelEdited} onClick={saveName}>{t("保存")}</Button></div></aside></div>}</>,editorHost)}</>;
}
