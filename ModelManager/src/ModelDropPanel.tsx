import {useContext,useEffect,useLayoutEffect,useMemo,useRef,useState,type ReactNode,type PointerEvent} from 'react';
import {ProjectActive,type State,type Row} from './api';
import {t,uiName,uiLanguage} from './i18n';
import {realityRolesFor,realityRoleLabel} from './realityRoles';
import {gamePositions,gamePositionName} from './gamePositions';
import {modelPositionResolver,type ModelView} from './modelPosition';
import CodeName from './CodeName';
import ListPanel from './ListPanel';
import './modelDrop.css';

type Target={id:string;label:string;row:Row};
function catalogue(state:State,view:ModelView,model:Row){
 const game=view==='game',resolve=modelPositionResolver(state,view);
 const family=state.families.find(f=>f.family_uid===model.family_uid);
 const current=game?resolve(family,model).route?.route_uid:model.reality_role||family?.reality_role;
 const groups=resolve.categories.map(c=>({code:c.code as string,name:c.name as string,
   sections:(c.children as Row[]).map(m=>({key:m.key,code:m.code,name:m.name,items:[] as Target[]}))}));
 const targets=new Map<string,Target>();
 let start='';
 for(const row of game?gamePositions(state):realityRolesFor(state)){
   const code=game?row.major_class||'X':row.major||'CUSTOM';
   const key=game?row.subrange||'pending':row.group||'自定义';
   let group=groups.find(g=>g.code===code);
   if(!group&&game){
     group={code,name:code==='X'?'未分类':code,sections:[]};
     groups.push(group);
   }
   if(!group)continue;
   let section=group.sections.find(s=>s.key===key);
   if(!section&&game){
     section={key,code:'',name:key==='pending'?'未分类':key,items:[]};
     group.sections.push(section);
   }
   if(!section)continue;
   const id=game?row.route_uid:row.id;
   const target={id,label:game?gamePositionName(row):realityRoleLabel(row),row};
   targets.set(id,target);
   section.items.push(target);
   if(id===current)start=code;
 }
 return {current,start,targets,groups:groups.filter(g=>g.sections.some(s=>s.items.length))};
}

type Props={state:State;view:ModelView;disabled:boolean;header:ReactNode;children:ReactNode;
 onMove:(model:Row,target:Target)=>void};

function Board({model,state,view,finish}:{model:Row;state:State;view:ModelView;finish:React.RefObject<((x:number,y:number)=>Target|undefined)|null>}){
 const {groups,current,start,targets}=useMemo(()=>catalogue(state,view,model),[state,view,model]);
 const [major,setMajor]=useState(start||groups[0]?.code);
 const group=groups.find(g=>g.code===major);
 const en=uiLanguage()==='en';
 const body=useRef<HTMLDivElement>(null);
 const root=useRef<HTMLDivElement>(null);
 useLayoutEffect(()=>{
   const panel=body.current!;
   panel.scrollTop=0;
   const here=panel.querySelector<HTMLElement>('[data-current=true]');
   if(here){
     const delta=here.getBoundingClientRect().top-panel.getBoundingClientRect().top;
     panel.scrollTop=delta-(panel.clientHeight-here.clientHeight)/2;
   }
   let x=0,y=0,frame=0,hover:HTMLElement|null=null,tab='',timer=0;
   const hit=(x:number,y:number)=>{
     const item=document.elementFromPoint(x,y)?.closest<HTMLElement>('[data-drop-role],[data-drop-major]');
     return item&&root.current?.contains(item)?item:null;
   };
   const update=()=>{
     const item=hit(x,y);
     const next=item?.dataset.dropMajor||'';
     if(tab!==next){
       window.clearTimeout(timer);
       tab=next;
       if(tab&&tab!==major)timer=window.setTimeout(()=>setMajor(tab),240);
     }
     if(hover!==item){
       hover?.removeAttribute('data-over');hover=item;
       hover?.setAttribute('data-over','');
     }
   };
   const scroll=()=>{
     frame=0;
     const box=panel.getBoundingClientRect();
     if(x<box.left||x>box.right||y<box.top||y>box.bottom)return;
     const delta=Math.max(0,32-box.bottom+y)-Math.max(0,32-y+box.top);
     const old=panel.scrollTop;
     if(delta)panel.scrollTop+=Math.sign(delta)*Math.ceil(Math.abs(delta)/3);
     if(panel.scrollTop!==old){update();frame=requestAnimationFrame(scroll);}
   };
   const move=(e:globalThis.PointerEvent)=>{
     x=e.clientX;y=e.clientY;update();
     if(!frame)frame=requestAnimationFrame(scroll);
   };
   window.addEventListener('pointermove',move,true);
   panel.addEventListener('scroll',update,true);
   // A board appearing under a stationary pointer must never commit a move.
   finish.current=(a,b)=>{
     const node=hit(a,b),id=node?.dataset.dropRole;
     return node===hover&&id&&id!==current?targets.get(id):undefined;
   };
   return ()=>{
     finish.current=null;
     hover?.removeAttribute('data-over');
     window.removeEventListener('pointermove',move,true);
     panel.removeEventListener('scroll',update,true);
     window.clearTimeout(timer);cancelAnimationFrame(frame);
   };
 },[major,current,targets]);
 return <div className="role-drop-backdrop" ref={root}>
   <div className="role-drop-board" data-drop-view={view}>
     <div className="drop-title"><strong>{t(view==='game'?'游戏定位':'现实定位')}</strong>
       <b>{uiName(model)||t('未命名')}</b><span>{en?'Drop on a III card':'松开移至 III 级定位'}</span><kbd>Esc</kbd>{t('取消')}</div>
     <div className="drop-majors"><span className="level-badge">I</span>
       {groups.map(g=><span key={g.code} data-drop-major={g.code} data-active={g===group}>{t(g.name)}</span>)}
     </div>
     <div className="drop-body" ref={body}>
       {group?.sections.filter(s=>s.items.length).map(section=><section key={section.key}>
         <div className="drop-line"><CodeName level="II" code={section.code} name={section.name}/>
           <i/><small>{section.items.length} {en?(section.items.length===1?'role':'roles'):'个定位'}</small></div>
         <div className="drop-cards">{section.items.map(({id,row,label})=>
           <div key={id} data-drop-role={id} data-current={id===current} title={[row.code||row.archetype,label,id===current?(en?'Current':'当前'):''].filter(Boolean).join(' · ')}>
             <CodeName level="III" code={row.code||row.archetype||'—'} name={label}/>
             {id===current&&<small>{en?'Current':'当前'}</small>}
           </div>)}</div>
       </section>)}
     </div>
   </div>
 </div>;
}

export default function ModelDropPanel({state,view,disabled,header,children,onMove}:Props){
 const active=useContext(ProjectActive);
 const enabled=active&&!disabled;
 const [drag,setDrag]=useState<Row>();
 const start=useRef<{id:number;x:number;y:number;row:HTMLElement}|null>(null);
 const swallow=useRef(false);
 const finish=useRef<((x:number,y:number)=>Target|undefined)|null>(null);
 function cancel(){start.current=null;setDrag(undefined);}
 useEffect(()=>{cancel();},[enabled,state,view]);
 useEffect(()=>{
   if(!drag)return;
   const key=(e:KeyboardEvent)=>{
     if(e.key==='Escape'){e.preventDefault();e.stopPropagation();cancel();}
   };
   window.addEventListener('blur',cancel);
   window.addEventListener('keydown',key,true);
   return ()=>{window.removeEventListener('blur',cancel);window.removeEventListener('keydown',key,true);};
 },[drag]);
 function down(e:PointerEvent){
   if(!e.isPrimary||e.button!==0)return;
   swallow.current=false;
   const row=(e.target as HTMLElement).closest<HTMLElement>('[data-row-uid]');
   if(!enabled||!row||e.pointerType==='touch')return;
   start.current={id:e.pointerId,x:e.clientX,y:e.clientY,row};
   row.setPointerCapture(e.pointerId);
 }
 function move(e:PointerEvent){
   const s=start.current;
   if(!s||s.id!==e.pointerId||drag||Math.hypot(e.clientX-s.x,e.clientY-s.y)<7)return;
   if(!(e.buttons&1)){cancel();return;}
   const model=state.models.find(m=>m.model_uid===s.row.dataset.rowUid&&!m.deleted);
   if(model){swallow.current=true;setDrag(model);}
 }
 function up(e:PointerEvent){
   if(start.current?.id!==e.pointerId)return;
   const target=finish.current?.(e.clientX,e.clientY);
   cancel();
   if(enabled&&drag&&target)onMove(drag,target);
 }
 return <>
   <ListPanel header={header} data-role-drag={enabled} onPointerDown={down} onPointerMove={move}
     onPointerUp={up} onPointerCancel={cancel} onLostPointerCapture={cancel}
     onDragStart={e=>{if(start.current)e.preventDefault();}}
     onClickCapture={e=>{if(swallow.current&&e.detail){e.stopPropagation();e.preventDefault();swallow.current=false;}}}>
     {children}
   </ListPanel>
   {enabled&&drag&&<Board model={drag} state={state} view={view} finish={finish}/>}
 </>;
}
