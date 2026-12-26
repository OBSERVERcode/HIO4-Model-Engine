import {savePreference} from './preferences';
import {useLayoutEffect,useRef} from 'react';
import {t} from './i18n';

const left={key:'hio4-navigation-width',variable:'--tree-width',min:184,max:460,initial:224};
const right={key:'hio4-editor-width',variable:'--editor-width',min:300,max:640,initial:365};
type Pane=typeof left;
function clamp(n:number,pane:Pane,limit=pane.max){
  return Math.max(pane.min,Math.min(limit,Math.round(n)));
}
function draw(pane:Pane,value:number|null){
  const root=document.documentElement.style;
  if(value===null)root.removeProperty(pane.variable);
  else root.setProperty(pane.variable,clamp(value,pane)+'px');
}
function restore(pane:Pane){
  const raw=Number(localStorage.getItem(pane.key));
  draw(pane,Number.isFinite(raw)&&raw>0?raw:null);
}


// The shared preference stays intact when a smaller window temporarily limits a pane.
export default function SidebarResize({editor=false}:{editor?:boolean}){
  const pane=editor?right:left;
  const direction=editor?-1:1;
  const handle=useRef<HTMLDivElement>(null);
  const drag=useRef<{pointer:number;x:number;width:number}|null>(null);
  function panel(){return handle.current!.closest<HTMLElement>(editor?'.editor-shell':'.project-nav')!;}
  function size(){return editor?panel().offsetWidth:panel().querySelector<HTMLElement>('.nav-tree')!.offsetWidth;}
  function limit(){
    if(!editor)return Math.max(left.min,Math.min(left.max,window.innerWidth-540));
    const rail=panel().closest('.body')!.querySelector<HTMLElement>('.project-nav')!;
    const reserved=window.innerWidth<=800?44:rail.offsetWidth+420;
    return Math.max(right.min,Math.min(right.max,window.innerWidth-reserved));
  }
  function commit(value:number|null){
    if(value===null)savePreference(pane.key,null);
    else savePreference(pane.key,String(clamp(value,pane,limit())));
    restore(pane);
  }
  useLayoutEffect(()=>{
    restore(pane);
    const el=handle.current!, parent=panel();
    const rail=parent.closest('.body')!.querySelector<HTMLElement>('.project-nav')!;
    function update(){
      const max=limit();
      parent.style.setProperty('--pane-max',max+'px');
      el.setAttribute('aria-valuemax',String(max));
      el.setAttribute('aria-valuenow',String(size()||pane.initial));
    }
    update();
    const observer=new ResizeObserver(update);
    observer.observe(rail);
    observer.observe(editor?parent:parent.querySelector('.nav-tree')!);
    window.addEventListener('resize',update);
    return ()=>{
      observer.disconnect();
      window.removeEventListener('resize',update);
      parent.style.removeProperty('--pane-max');
      if(drag.current){parent.classList.remove('resizing');restore(pane);}
    };
  },[editor]);
  const label=editor?t('拖动调整编辑栏宽度，双击恢复默认'):t('拖动调整侧栏宽度，双击恢复默认');
  function finish(){
    drag.current=null;
    panel().classList.remove('resizing');
    restore(pane);
  }
  return <div role="separator" tabIndex={0} ref={handle} className={editor?'editor-resize':'sidebar-resize'}
    aria-orientation="vertical" aria-label={label} title={label} aria-valuemin={pane.min}
    onPointerDown={e=>{
      if(!e.isPrimary||e.button!==0)return;
      drag.current={pointer:e.pointerId,x:e.clientX,width:size()};
      panel().classList.add('resizing');
      e.currentTarget.setPointerCapture(e.pointerId);
    }}
    onPointerMove={e=>{
      const d=drag.current;
      if(d&&d.pointer===e.pointerId)draw(pane,clamp(d.width+direction*(e.clientX-d.x),pane,limit()));
    }}
    onPointerUp={e=>{
      const d=drag.current;
      if(!d||d.pointer!==e.pointerId)return;
      if(e.clientX!==d.x)commit(d.width+direction*(e.clientX-d.x));
      finish();
    }}
    onLostPointerCapture={()=>{if(drag.current)finish();}}
    onDoubleClick={()=>commit(null)}
    onKeyDown={e=>{
      if(e.key==='Escape'&&drag.current){finish();return;}
      const step=(e.shiftKey?32:8)*direction, width=size();
      const values:Record<string,number|null>={ArrowLeft:width-step,ArrowRight:width+step,Home:pane.min,End:limit(),Enter:null};
      if(Object.hasOwn(values,e.key)){e.preventDefault();commit(values[e.key]);}
    }}/>;
}

export function CloseEditorIcon(){
  return <svg viewBox="0 0 18 18" strokeWidth="1.45" strokeLinecap="round" aria-hidden="true">
    <rect x="1.5" y="2" width="15" height="14" rx="3"/>
    <path d="M13 5.5v7"/>
  </svg>;
}
