import {createElement, useRef, useState, type ReactNode} from 'react';
import {Button} from '@fluentui/react-components';
import {t} from './i18n';
import './bb.css';

type Block={tag:string; arg:string; raw:string; children:ReactNode[]};
const tags:Record<string,string>={h1:'h1',h2:'h2',h3:'h3',b:'strong',i:'em',u:'u',strike:'s',list:'ul',olist:'ol','*':'li',tr:'tr',td:'td',th:'th'};
function renderBlock({tag,arg,children:c}:Block,key:number){
 switch(tag){
  case 'url':return <span key={key} className="bb-link" title={arg}>{c.length?c:arg}</span>;
  case 'img':return <span key={key} className="bb-link">▧ {c}</span>;
  case 'quote':return <blockquote key={key}>{arg&&<strong>{arg}<br/></strong>}{c}</blockquote>;
  case 'spoiler':return <span key={key} tabIndex={0} className="bb-spoiler">{c}</span>;
  case 'table':return <table key={key} className={/noborder=1/i.test(arg)?'bb-borderless':''} style={/equalcells=1/i.test(arg)?{tableLayout:'fixed',width:'100%'}:{}}><tbody>{c}</tbody></table>;
  default:return createElement(tags[tag],{key},...c);
 }
}
// Never interpret user HTML or request remote resources in the desktop app.
export function preview(text:string){
 const root:Block={tag:'root',arg:'',raw:'',children:[]};
 const stack=[root],top=()=>stack[stack.length-1];
 function append(value:ReactNode){
  if(typeof value==='string'&&!value.trim()&&['list','olist','table','tr'].includes(top().tag))return;
  top().children.push(value);
 }
 let pos=0,seq=0;
 function close(){const b=stack.pop()!;append(renderBlock(b,seq++))}
 const pattern=/\[(\/?)(h[123]|b|i|u|strike|list|olist|\*|table|tr|th|td|spoiler|quote|url|img|code|noparse|hr)(?:[= ]([^\]\n]*))?\]/gi;
 for(let m;(m=pattern.exec(text));){
  append(text.slice(pos,m.index));pos=pattern.lastIndex;
  const [raw,end,name,arg='']=m,tag=name.toLowerCase();
  if(tag==='hr'){if(!end)append(<hr key={seq++}/>);continue}
  if(end){
   if((tag==='list'||tag==='olist')&&top().tag==='*')close();
   if(top().tag===tag)close();else append(raw);
   continue;
  }
  if(tag==='code'||tag==='noparse'){
   const stop=new RegExp('\\[/'+tag+'\\]','ig');stop.lastIndex=pos;
   const hit=stop.exec(text);
   if(!hit){append(text.slice(m.index));pos=text.length;break}
   const literal=text.slice(pos,hit.index);
   append(tag==='code'?<pre key={seq++}>{literal}</pre>:literal);
   pos=pattern.lastIndex=stop.lastIndex;continue;
  }
  if(tag==='*'&&top().tag==='*')close();
  if(stack.length>40||(tag==='*'&&!['list','olist'].includes(top().tag))){append(raw);continue}
  stack.push({tag,arg,raw,children:[]});
 }
 append(text.slice(pos));
 if(top().tag==='*')close();
 while(stack.length>1){const b=stack.pop()!;append([b.raw,b.children])}
 return root.children;
}
const tools=[
 ['h1','H1','一级标题'],['h2','H2','二级标题'],['h3','H3','三级标题'],
 ['b','B','粗体'],['i','I','斜体'],['u','U','下划线'],['strike','S','删除线'],
 ['list','• ≡','无序列表'],['olist','1. ≡','有序列表'],['url','链接'],['img','图片'],['quote','引用'],
 ['code','代码'],['spoiler','剧透'],['hr','分隔线'],['table','表格'],['noparse','原样显示']
];
function View({text}:{text:string}){
 return <div className="bb-output" role="region" aria-label={t('预览')}>{text?preview(text):t('暂无介绍')}</div>
}
export function BBEditor({text,language,onChange}:{text:string;language:string;onChange:(s:string)=>void}){
 const [reading,read]=useState(false),[draft,setDraft]=useState('');
 const dialog=useRef<HTMLDialogElement>(null),area=useRef<HTMLTextAreaElement>(null);
 function insert(tag:string){
  const el=area.current!;el.focus();
  const a=el.selectionStart,b=el.selectionEnd,sel=draft.slice(a,b);
  let before='['+tag+']',inside=sel||t('文本'),after='[/'+tag+']';
  if(tag==='list'||tag==='olist'){before+='\n[*]';inside=inside.split('\n').join('\n[*]');after='\n'+after}
  if(tag==='url'){before='[url=';inside='https://';after=']'+(sel||t('链接'))+after}
  if(tag==='img')inside=sel||'https://';
  if(tag==='hr')inside='';
  if(tag==='table'){before+='\n[tr][th]';inside=sel||'A';after='[/th][th]B[/th][/tr]\n[tr][td]1[/td][td]2[/td][/tr]\n'+after}
  const value=before+inside+after;
  if(!document.execCommand('insertText',false,value))setDraft(draft.slice(0,a)+value+draft.slice(b));
  const start=a+before.length;
  requestAnimationFrame(()=>el.setSelectionRange(start,start+inside.length));
 }
 return <div className="bb-control">
  <div className="bb-head"><strong>{t('创意工坊介绍')} · BBCode</strong>
   <Button size="small" appearance={!reading?'primary':'subtle'} aria-pressed={!reading} onClick={()=>read(false)}>{t('源码')}</Button>
   <Button size="small" appearance={reading?'primary':'subtle'} aria-pressed={reading} onClick={()=>read(true)}>{t('预览')}</Button>
   <Button size="small" onClick={()=>{setDraft(text);dialog.current?.showModal();area.current?.focus()}}>{t('打开编辑器')} ↗</Button>
  </div>
  {reading?<View text={text}/>:<textarea aria-label={t('创意工坊介绍')} rows={8} spellCheck={false} value={text} placeholder={t('输入 BBCode 或拖入 .bbcode、.txt、.md 文件')} onChange={e=>onChange(e.target.value)}/>}
  <dialog ref={dialog} className="bb-modal" aria-label={t('介绍编辑器')} onDrop={e=>{e.stopPropagation();if(e.dataTransfer.files.length)e.preventDefault()}}>
   <div className="bb-head"><strong>{t('介绍编辑器')} · {language}</strong><Button appearance="subtle" aria-label={t('关闭')} onClick={()=>dialog.current?.close()}>×</Button></div>
   <div className="bb-tools">{tools.map(([tag,label,hint])=><Button key={tag} size="small" title={t(hint||label)+' ['+tag+']'} data-tag={tag} onMouseDown={e=>e.preventDefault()} onClick={()=>insert(tag)}>{t(label)}</Button>)}</div>
   <div className="bb-panes"><div><strong>BBCode · {t('源码')}</strong><textarea ref={area} aria-label="BBCode" spellCheck={false} value={draft} onChange={e=>setDraft(e.target.value)} onKeyDown={e=>{if(e.ctrlKey&&!e.altKey&&['b','i','u'].includes(e.key.toLowerCase())){e.preventDefault();insert(e.key.toLowerCase())}}}/></div>
    <div><strong>{t('实时预览')}</strong><View text={draft}/></div></div>
   <div className="bb-head"><small>{t('本地模拟预览，外部图片和链接仅显示占位或文字。')}</small><Button onClick={()=>dialog.current?.close()}>{t('取消')}</Button><Button appearance="primary" onClick={()=>{if(draft!==text)onChange(draft);dialog.current?.close()}}>{t('应用')}</Button></div>
  </dialog>
 </div>
}
