import {useLayoutEffect,useRef} from 'react';
import {localizeMessage, t} from './i18n';
import {Field,Input,Button} from '@fluentui/react-components';
declare global {interface Window{physicalFiles?:{choose:(kind?:string,currentPath?:string)=>Promise<string[]>;pathFor:(file:File)=>string}}}
export default function PathField({label,value,onChange,onPick,directory=false,kind,required=false,error,clearLabel}:{clearLabel?:string;directory?:boolean;kind?:'cover'|'markdown'|'texture'|'dds'|'mesh'|'animation';label:string;value:string;onChange:(value:string)=>void;onPick?:(value:string)=>void;required?:boolean;error?:string}){
 const input=useRef<HTMLInputElement>(null);
 function revealName(){
   const field=input.current;
   if(field&&kind&&['mesh','animation','texture','dds'].includes(kind))field.scrollLeft=field.scrollWidth;
 }
 useLayoutEffect(()=>{if(document.activeElement!==input.current)revealName();},[value,kind]);
 return <Field label={<span>{label} {required&&<span className="field-required">{t("必填")}</span>}</span>} validationState={error?'error':undefined} validationMessage={error && localizeMessage(error)}><div className="path-input-row" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();const file=e.dataTransfer.files[0];if(file){const path=window.physicalFiles?.pathFor(file);if(path)(onPick||onChange)(path);}}}><Input ref={input} onBlur={revealName} title={value} value={value} placeholder={directory?t("输入目录路径，或选择目录"):t("输入路径，或拖入文件")} onChange={(_,d)=>onChange(d.value)}/>{value&&<Button aria-label={clearLabel||t("删除{0}", label)} onClick={()=>onChange('')}>{clearLabel||"×"}</Button>}<Button disabled={!window.physicalFiles} onClick={async()=>{const paths=await window.physicalFiles!.choose(directory?'directory':kind,value);if(paths[0])(onPick||onChange)(paths[0]);}}>{directory ? t(value ? "修改目录" : "选择目录") : t(value ? "修改文件" : "选择文件")}</Button></div></Field>;
}
