import {useAdvanced} from './DisplayMode';
import {Button,Input,Select} from '@fluentui/react-components';
import {useId,useLayoutEffect,useRef,useState,type ReactNode} from 'react';
import {t,useUiLanguage} from './i18n';
import type {Row} from './api';
import './namePattern.css';

type Props={
 kind:'model'|'Name1'|'Name3'|'Name4';
 label:string;
 value:string;
 disabled?:boolean;
 following?:boolean;
 toggle?:ReactNode;
 change:(next:string)=>void;
};

// These two sets follow hio4_symbols.localized_name and titles_027f3.caption.
export function NamePattern({kind,label,value,change,disabled,following,toggle}:Props){
 const en=useUiLanguage()==='en',advanced=useAdvanced();
 const id=useId();
 const input=useRef<HTMLInputElement>(null);
 // Start at the end without focusing. A select can take focus without firing
 // focus on the text box, so always use its native saved selection.
 const caret=useRef<number|null>(value.length);
 const [overflow,setOverflow]=useState(false);
 const model=kind==='model';
 const role=kind==='Name4'&&!following?(en?'Self-propelled artillery':'自行火炮'):(en?'Modern tank':'现代坦克');
 const fields:Record<string,[string,string]>=model?{
  name:[en?'Model name':'型号名称',en?'M48 Patton':'M48 巴顿'],
  year:[en?'Year':'年份','1952'],
  country:[en?'Country code':'国家代码','USA'],
  author:[en?'Author':'作者',en?'Author':'作者']
 }:{
  role:[en?'Role':'定位',role],
  year:[en?'Year':'年份','1980']
 };
 const token=/\{([^{}]*)\}/g;
 const invalid=(!model&&!value.trim())||/[{}]/.test(value.replace(token,''))||
  Array.from(value.matchAll(token)).some(m=>!Object.hasOwn(fields,m[1]))||
  /["\\\x00-\x1f]/.test(value)||(!model&&value.includes('$'));
 let preview=value.replace(token,(_,key)=>fields[key]?.[1]??'').trim();
 if(model&&!value.includes('{name}'))preview=(preview+' '+fields.name[1]).trim();

 useLayoutEffect(()=>{
  if(caret.current!==null){
   input.current?.setSelectionRange(caret.current,caret.current);
   caret.current=null;
  }
  setOverflow(false);
 },[value]);
 function insert(part:string){
  const el=input.current;
  if(!el||!part)return;
  const start=el.selectionStart??value.length;
  const end=el.selectionEnd??start;
  const next=value.slice(0,start)+part+value.slice(end);
  el.focus();
  if(next.length>160){setOverflow(true);return}
  setOverflow(false);
  const pos=start+part.length;
  if(value===next){el.setSelectionRange(pos,pos);return}
  caret.current=pos;
  change(next);
 }
 const action=en?'Insert field':'插入字段';
 return <div className="name-pattern" data-name-pattern={kind}>
  <div className="pattern-toolbar">
   <label htmlFor={id}>{label}</label>
   <Select size="small" disabled={disabled} aria-label={label+' · '+action} value="" onChange={(_,d)=>insert(d.value)}>
    <option value="" disabled>{action}</option>
    {Object.entries(fields).map(([key,[title]])=>{
     const part='{'+key+'}';
     return <option key={key} value={part}>{title}{advanced&&' · '+part}</option>;
    })}
   </Select>
  </div>
  <Input id={id} ref={input} aria-label={label} aria-describedby={id+'-example'} disabled={disabled}
   maxLength={160} value={value} onChange={(_,d)=>change(d.value)}/>
  {advanced&&kind!=='Name3'&&kind!=='Name4'&&<small>{en?'Brackets are literal. Example ':'方括号原样显示。示例 '}<code>{model?'[{year}] {name}':'{role} [{year}]'}</code></small>}
  <div className="pattern-caption"><small id={id+'-example'} aria-live="polite">
   {overflow?(en?'Not inserted. The format would exceed 160 characters.':'插入后会超过 160 个字符，已保留原内容。'):
    invalid?(en?'Check the fields, brackets and punctuation.':'请检查字段、括号和标点。'):
    <>{en?'Example':'示例'}　<strong>{preview}</strong></>}
  </small>{toggle}</div>
 </div>;
}

export function titleSettings(project:Row){
 return {interface_name_formats:project.interface_name_formats??{},interface_name_follow:project.interface_name_follow??{}};
}

type TitleSettings=ReturnType<typeof titleSettings>;
export function ProjectTitlePatterns({value,change,disabled=false}:{
 value:TitleSettings;change:(next:TitleSettings)=>void;disabled?:boolean;
}){
 const en=useUiLanguage()==='en',advanced=useAdvanced();
 const {interface_name_formats:formats,interface_name_follow:follow}=value;
 const pattern=(id:string)=>formats[id]??'{role} [{year}]';
 const updateFollow=(flags:Row)=>change({...value,interface_name_follow:{...follow,...flags}});
 const title=t('项目默认名称格式');
 const mode=(id:string)=>follow[id]===true?'full':follow[id]==='format'?'format':'independent';
 function selector(id?:string){
  const current=id?mode(id):mode('Name3')===mode('Name4')?mode('Name3'):'mixed';
  return <select data-follow-title={id} data-follow-all={!id||undefined} disabled={disabled} value={current}
   aria-label={(id||'Name3 + Name4')+(en?' · Follow Name1':' · 跟随 Name1')} onChange={e=>{
    const v=e.target.value==='format'?'format':e.target.value==='full';
    updateFollow(id?{[id]:v}:{Name3:v,Name4:v});
   }}>
   {current==='mixed'&&<option disabled value="mixed">{en?'Mixed':'分别设置'}</option>}
   <option value="independent">{en?'Independent':'独立设置'}</option>
   <option value="format">{en?'Use Name1 format':'只跟随 Name1 格式'}</option>
   <option value="full">{en?'Use Name1 text':'完全跟随 Name1'}</option>
  </select>
 }
 return <section className="settings-block project-title-patterns" data-title-formats aria-label={title}>
  <header>{title}</header>
  <div className="setting-body">
   <label className="follow-both">{advanced?'Name3 + Name4':en?'Production and type':'生产卡与装备类型'} {selector()}</label>
   {([['Name1','科研名称'],['Name3','空白生产卡'],['Name4','装备类型 · 细分定位']] as const).map(([id,label])=>{
    const linked=id!=='Name1'&&!!follow[id];
    return <NamePattern key={id} kind={id} label={advanced?id+' · '+t(label):t(label)} value={pattern(linked?'Name1':id)}
     disabled={disabled||linked} following={follow[id]===true}
     toggle={id!=='Name1'&&selector(id)}
     change={text=>change({...value,interface_name_formats:{...formats,[id]:text}})}/>;
   })}
   <small>{en?'Format keeps the equipment role. Full follows research text. Independent patterns are retained. Individual overrides win.':'只跟随格式会保留本项定位，完全跟随会使用科研名称。独立格式会保留，单项指定优先。'}</small>
   <Button type="button" size="small" disabled={disabled} onClick={()=>change(titleSettings({}))}>{t('恢复三个默认格式')}</Button>
  </div>
 </section>;
}
