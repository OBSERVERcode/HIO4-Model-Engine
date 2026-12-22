import type {InputHTMLAttributes,ReactNode} from 'react';
import {useUiLanguage} from './i18n';

type Props=Omit<InputHTMLAttributes<HTMLInputElement>,'type'|'onChange'|'checked'> & {
 label:ReactNode; checked:boolean; onChange:(checked:boolean)=>void; mixed?:boolean; hint?:ReactNode;
};

export function ExportSwitch({label,checked,onChange,mixed=false,hint,...input}:Props){
 const en=useUiLanguage()==='en';
 return <label className="export-toggle">
  <span>{label}{hint&&<small>{hint}</small>}</span>
  <input {...input} type="checkbox" role={mixed?'checkbox':'switch'} checked={checked}
    aria-checked={mixed?'mixed':checked} ref={node=>{if(node)node.indeterminate=mixed}}
    title={mixed?(en?'Some selected':'已选部分'):checked?(en?'On':'已开启'):(en?'Off':'已关闭')}
    onChange={e=>onChange(e.currentTarget.checked)}/>
 </label>;
}

export function GroupSwitch({values,...props}:Omit<Props,'checked'|'mixed'> & {values:boolean[]}){
 const count=values.filter(Boolean).length;
 return <ExportSwitch {...props} label={<>{props.label} <small className="export-count">{count} / {values.length}</small></>}
  checked={!!count&&count===values.length} mixed={!!count&&count<values.length} disabled={props.disabled||!values.length}/>;
}
