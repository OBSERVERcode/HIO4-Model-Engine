import {t as uiText} from './i18n';
import {useLayoutEffect,useRef,type ReactNode} from 'react';
import {Dismiss16Regular} from '@fluentui/react-icons';

export default function InlineEditor({accessibleTitle,anchor,close,title,locked,children}:{
 anchor:HTMLElement|null;close:()=>void;accessibleTitle:string;title:ReactNode;locked:boolean;children:ReactNode;
}){
 const panel=useRef<HTMLDivElement>(null);
 const dismiss=useRef(close);
 dismiss.current=close;
 useLayoutEffect(()=>{
    const node=panel.current!;
    const layout=()=>{
       const rect=anchor?.getBoundingClientRect();
       const gap=10, w=node.offsetWidth,h=node.offsetHeight;
       const left=rect?.left??(window.innerWidth-w)/2,top=rect?.top??(window.innerHeight-h)/2;
       const right=rect?.right??left,bottom=rect?.bottom??top;
       const side=right+gap+w<window.innerWidth-gap?right+gap:left-w-gap>gap?left-w-gap:null;
       const x=side??left;
       const y=side!==null?top:bottom+h+gap<window.innerHeight?bottom+gap:top-gap-h;
       node.style.left=Math.max(gap,Math.min(window.innerWidth-w-gap,x))+'px';
       node.style.top=Math.max(gap,Math.min(window.innerHeight-h-gap,y))+'px';
    };
    const outside=(e:Event)=>{
       if((e.target as Element).closest(".display-toggle,[data-history]")||node.contains(e.target as Node)||anchor?.contains(e.target as Node))return;
       dismiss.current();
    };
    const key=(e:KeyboardEvent)=>{
       if(e.key==='Escape'&&!e.isComposing){e.preventDefault();dismiss.current();anchor?.focus({preventScroll:true});}
    };
    layout();
    const observer=new ResizeObserver(layout);observer.observe(node);
    window.addEventListener('resize',layout);
    document.addEventListener('pointerdown',outside,true);
    document.addEventListener('keydown',key);
    const main=anchor?.closest('main');
    main?.addEventListener('scroll',layout,true);
    const input=node.querySelector<HTMLInputElement>('input[data-name],input[data-binding-field],input:not([type=checkbox])');
    if(input){input.focus({preventScroll:true});input.select();}
    else node.querySelector('select')?.focus({preventScroll:true});
    return ()=>{
      observer.disconnect();window.removeEventListener('resize',layout);
      document.removeEventListener('pointerdown',outside,true);
      document.removeEventListener('keydown',key);
      main?.removeEventListener('scroll',layout,true);
    };
 },[anchor,title]);
 return <div className="gi-inline gi-pane" ref={panel} role="dialog" aria-label={accessibleTitle} inert={locked}
    onKeyDown={e=>{if(e.key==='Enter'&&!e.nativeEvent.isComposing&&(e.target as HTMLElement).tagName==='INPUT'){e.preventDefault();close();}}}>
    <header><strong>{title}</strong><button type="button" className="editor-toggle" aria-label={uiText("关闭编辑")} onClick={close}><Dismiss16Regular/></button></header>
    <div className="gi-form">{children}</div>
    <footer><small>{uiText("改动已记入项目草稿")}</small><button type="button" onClick={close}>{uiText("完成")}</button></footer>
 </div>;
}
