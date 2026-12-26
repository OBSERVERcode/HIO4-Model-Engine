import {createContext,useContext,useEffect,useLayoutEffect,useRef,useState} from 'react';
import {ArrowLeft16Regular,ArrowRight16Regular,ArrowUndo16Regular,ArrowRedo16Regular} from '@fluentui/react-icons';
import {ProjectActive,useProjectId,type Row,type Snapshot} from './api';
import {useUiLanguage} from './i18n';
import './projectHistory.css';

type Direction='undo'|'redo';
type Place={route:Row;target?:string};
type Edit={before:unknown;after:unknown;place:Place;time:number};
export type Draft={flush?:()=>Promise<unknown>;writing?:boolean;busy?:boolean;scope:string;value:unknown;dirty:boolean;apply:(v:any)=>void};
export type GamePoint={route:Row;draft:Row;apply:(v:Row)=>void;revision:number};
export const PanelHistory=createContext<(entry:Draft|undefined)=>void>(()=>{});
export function usePanelHistory<T>(key:string|null,value:T,apply:(value:T)=>void,busy:boolean){
 const report=useContext(PanelHistory);
 const signature=key?JSON.stringify(value):'';
 const initial=useRef({key,signature});
 useLayoutEffect(()=>{
   if(!key){initial.current={key,signature};return}
   if(initial.current.key!==key)initial.current={key,signature};
   report({scope:'panel:'+key,value,dirty:signature!==initial.current.signature,apply,busy});
   return ()=>report(undefined);
 },[key,signature,report,busy]);
 return !!key&&key===initial.current.key&&signature!==initial.current.signature;
}
type Options={
 snapshot:Snapshot|null;route:Row;draft?:Draft;busy:boolean;
 navigate:(where:Row,state:Snapshot)=>void;
 commit:(direction:Direction,where?:Row)=>Promise<boolean>;
 warn:(message:string)=>void;
};
function push<T>(list:T[],item:T){
 list.push(item);
 if(list.length>100)list.shift();
}
function control(target:Element){
 const row=target.closest('[data-row-uid],[data-binding],[data-equipment],[data-country],[data-role]');
 const el=target.closest('input,select,textarea,button,[tabindex]');
 if(el?.matches('input,textarea,select')&&el.closest('.editor,.gi-inline')){
   const container=el.closest('.editor,.gi-inline')!;
   const peers=Array.from(container.querySelectorAll(el.tagName));
   if(!el.matches('[aria-label],[data-binding-field],[data-local-key],[data-name]')){
     const parent=el.parentElement!;
     const index=Array.from(parent.children).indexOf(el)+1;
     const id=peers.indexOf(el);
     if(index>0&&id>=0)return '@'+container.classList[0]+' '+el.tagName+' '+id;
   }
 }
 const attribute=(node:Element|null,keys:string[])=>{
   const key=keys.find(k=>node?.hasAttribute(k));
   return key?'['+key+'="'+CSS.escape(node!.getAttribute(key)!)+'"]':'';
 };
 return attribute(el,['data-binding-field','data-local-key','data-name'])||attribute(row,['data-row-uid','data-binding','data-equipment','data-country','data-role'])||
   attribute(el,['data-binding-field','data-name','data-view','data-local-key','data-name-key','aria-label','name']);
}
function makeHistory(){
 return {back:[] as Place[],forward:[] as Place[],current:undefined as Place|undefined,
   saved:new Map<number,Place>(),revision:-1,scope:'',last:undefined as unknown,
   undo:[] as Edit[],redo:[] as Edit[],restoring:false,locked:false,
   click:'',input:'',frame:0};
}
export function useProjectHistory({snapshot,route,draft,busy,navigate,commit,warn}:Options){
 const active=useContext(ProjectActive),id=useProjectId(),en=useUiLanguage()==='en';
 const [h]=useState(makeHistory);
 const [,refresh]=useState(0);
 const update=()=>refresh(n=>n+1);
 const rev=snapshot?.state.project.revision as number|undefined;
 const root=()=>document.getElementById('session-'+id);
 const ready=!!snapshot&&(route.page!=='game'||!!route.game?.eq);
 const place=():Place=>({route,target:h.click||undefined});
 useEffect(()=>{
   const node=root();
   const capture=(e:Event)=>{
     const el=e.target;
     if(!(el instanceof Element)||el.closest('.window-titlebar,[data-history]'))return;
     const selector=control(el);
     if(e.type==='input'||e.type==='change')h.input=selector;
     if(e.type==='click'&&selector&&el.matches('input,textarea,select')&&
        el.closest('.editor,.gi-inline,.gi-library')&&h.current&&h.current.target!==selector){
       push(h.back,h.current);
       h.current={route:h.current.route,target:selector};
       h.forward=[];
       update();
     }
     if(selector)h.click=selector;
   };
   const events=['click','change','input'];
   events.forEach(name=>node?.addEventListener(name,capture,true));
   return ()=>{events.forEach(name=>node?.removeEventListener(name,capture,true));cancelAnimationFrame(h.frame)};
 },[id,h]);
 function reveal(point:Place){
   cancelAnimationFrame(h.frame);
   let tries=0;
   const find=()=>{
     const node=root();
     if(!node||node.hidden)return;
     const fallback=point.route.page==='game'?'.gi-match.is-current [data-model],.gi-nodes [aria-pressed=true]':'.unit-selected';
     const [group,tag,index]=point.target?.split(' ')||[];
     const target=point.target?.startsWith('@')?node.querySelectorAll<HTMLElement>('.'+group.slice(1)+' '+tag)[Number(index)]:
       point.target&&node.querySelector<HTMLElement>(point.target);
     let el=target&&target.getClientRects().length?target:null;
     if(!el&&point.target&&tries++<45){h.frame=requestAnimationFrame(find);return}
     el??=node.querySelector<HTMLElement>(fallback);
     if(el){
       el.scrollIntoView({block:'nearest',inline:'nearest'});
       el.focus({preventScroll:true});
     }
   };
   h.frame=requestAnimationFrame(find);
 }
 useLayoutEffect(()=>{
   if(!snapshot||rev===undefined)return;
   let changed=false;
   if(h.revision!==rev){
     if(h.revision>=0&&!h.locked&&snapshot.history?.undo===rev){
       h.saved.set(rev,h.undo.at(-1)?.place||h.current||place());
       if(h.saved.size>100)h.saved.delete(h.saved.keys().next().value!);
     }
     h.revision=rev;
     h.scope='';
     h.undo=[];h.redo=[];
     h.input='';
     changed=true;
   }
   if(!ready){if(changed)update();return}
   if(!h.current||JSON.stringify(h.current.route)!==JSON.stringify(route)){
     if(h.current&&!h.restoring){
       push(h.back,h.current);
       h.forward=[];
     }
     h.current=place();
     changed=true;
   }
   h.restoring=false;
   const scope=draft?.scope||'';
   if(scope!==h.scope){
     h.scope=scope;h.last=draft?.value;h.undo=[];h.redo=[];changed=true;
   }else if(draft&&draft.value!==h.last){
     if(JSON.stringify(draft.value)!==JSON.stringify(h.last)){
       const time=Date.now(),previous=h.undo.at(-1);
       const location={route,target:h.input||h.click||undefined};
       if(previous&&h.input&&previous.place.target===h.input&&time-previous.time<550&&!h.redo.length){
         previous.after=draft.value;previous.time=time;
       }else push(h.undo,{before:h.last,after:draft.value,place:location,time});
       h.redo=[];changed=true;
     }
     h.last=draft.value;
   }
   h.input='';
   if(changed)update();
 });
 function blocked(){
   const node=root();
   return busy||h.locked||!active||!snapshot||!ready||!!document.querySelector('[role=dialog]:not(.gi-inline):not([hidden]),dialog[open]')||
     !!node?.querySelector('[data-project-busy=true]')||
     (!draft?.scope.startsWith('panel:')&&!!node?.querySelector('[data-panel-edited=true]'));
 }
 function travel(direction:'back'|'forward'){
   if(blocked()||!snapshot)return;
   const next=h[direction].at(-1);
   if(!next)return;
   const sameRoute=JSON.stringify(route)===JSON.stringify(next.route);
   if(!sameRoute&&(draft?.scope.startsWith('panel:')||draft?.dirty&&(route.page!=='game'||next.route.page!=='game'))){
     warn(en?'Save or cancel the current edit first.':'请先保存或取消当前编辑');return;
   }
   h[direction].pop();
   if(h.current)push(direction==='back'?h.forward:h.back,h.current);
   h.current=next;h.restoring=true;h.click=next.target||'';
   if(!sameRoute)navigate(next.route,snapshot);
   reveal(next);update();
 }
 async function edit(direction:Direction){
   if(blocked()||!snapshot)return;
   const entry=h[direction].pop();
   if(entry&&draft){
     push(direction==='undo'?h.redo:h.undo,entry);
     h.last=direction==='undo'?entry.before:entry.after;
     h.restoring=true;
     if(route.page==='game'&&JSON.stringify(route)!==JSON.stringify(entry.place.route))navigate(entry.place.route,snapshot);
     draft.apply(h.last);reveal(entry.place);update();return;
   }
   if(draft?.dirty||draft?.scope.startsWith('panel:'))return;
   const key=snapshot.history?.[direction];
   if(key==null)return;
   const location=h.saved.get(key);
   h.locked=true;
   try{
     if(await commit(direction,location?.route)&&location)reveal(location);
   }finally{h.locked=false;update()}
 }
 const run=(cmd:Direction|'back'|'forward')=>cmd==='back'||cmd==='forward'?travel(cmd):void edit(cmd);
 useEffect(()=>{
   if(!active)return;
   const key=(e:KeyboardEvent)=>{
     if(e.defaultPrevented||e.isComposing||blocked())return;
     const name=e.key.toLowerCase(),modifier=e.ctrlKey||e.metaKey;
     if(e.altKey&&!modifier&&(name==='arrowleft'||name==='arrowright')){
       e.preventDefault();if(!e.repeat)travel(name==='arrowleft'?'back':'forward');return;
     }
     if(!modifier||e.altKey||!['z','y'].includes(name))return;
     const el=e.target;
     if(el instanceof HTMLElement&&(el.isContentEditable||el.matches('textarea,input:not([type=checkbox]):not([type=radio])')))return;
     e.preventDefault();if(!e.repeat)run(name==='y'||e.shiftKey?'redo':'undo');
   };
   window.addEventListener('keydown',key);
   return ()=>window.removeEventListener('keydown',key);
 });
 const can=(d:Direction)=>!!h[d].length||(!draft?.dirty&&!draft?.scope.startsWith('panel:')&&snapshot?.history?.[d]!=null);
 const buttons=[
   ['back',en?'Back':'后退','Alt+←',<ArrowLeft16Regular/>,!!h.back.length],
   ['forward',en?'Forward':'前进','Alt+→',<ArrowRight16Regular/>,!!h.forward.length],
   ['undo',en?'Undo':'撤销','Ctrl+Z',<ArrowUndo16Regular/>,can('undo')],
   ['redo',en?'Redo':'重做','Ctrl+Y / Ctrl+Shift+Z',<ArrowRedo16Regular/>,can('redo')],
 ] as const;
 return {edit,can,toolbar:<div className="project-history">{buttons.map(([cmd,label,shortcut,icon,enabled])=>
   <button type="button" key={cmd} data-history={cmd} aria-label={label} title={label+' ('+shortcut+')'}
     disabled={!ready||busy||!enabled} onClick={()=>run(cmd)}>{icon}</button>)}</div>};
}
