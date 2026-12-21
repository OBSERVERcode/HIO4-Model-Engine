import {t} from './i18n';
import {displayLabel} from './displayCodes';
import CodeName from './CodeName';
import {Children,isValidElement,useEffect,useState,type ReactNode,type ChangeEvent} from 'react';
import {Combobox,Option,type ComboboxProps} from '@fluentui/react-components';
export const selectPositioning:ComboboxProps['positioning']={position:'below',align:'start',strategy:'fixed',coverTarget:false,shiftToCoverTarget:false,autoSize:'height',offset:6,fallbackPositions:['above'],overflowBoundaryPadding:{top:44,bottom:8,start:8,end:8}};
function words(node:ReactNode):string {return Children.toArray(node).map(n=>isValidElement<{children?:ReactNode}>(n)?words(n.props.children):String(n)).join('');}
export default function SearchSelect({children,value,onChange,disabled,...rest}:{children:ReactNode;value?:string|number;onChange?:(e:ChangeEvent<HTMLSelectElement>)=>void;disabled?:boolean;[key:string]:any}){
 const options=Children.toArray(children).filter(isValidElement).map(node=>{const p=node.props as {value?:string;children?:ReactNode;disabled?:boolean};return {value:String(p.value??words(p.children)),label:displayLabel(words(p.children)),disabled:p.disabled};});
 const chosen=options.find(o=>o.value===String(value??''));const[query,setQuery]=useState<string|null>(null);
 useEffect(()=>setQuery(null),[value]);
 return <Combobox positioning={selectPositioning} listbox={{style:{maxHeight:320,overflowY:'auto'}}} {...rest} disabled={disabled} value={query??chosen?.label??''} selectedOptions={[String(value??'')]} placeholder={t("输入搜索或选择")} onChange={e=>setQuery(e.target.value)} onOpenChange={(_,d)=>{if(!d.open)setQuery(null);}} onOptionSelect={(_,d)=>{if(d.optionValue!==undefined){onChange?.({target:{value:d.optionValue}} as ChangeEvent<HTMLSelectElement>);setQuery(null);}}}>{options.filter(o=>query===null||o.label.toLowerCase().includes(query.toLowerCase())||o.value.toLowerCase().includes(query.toLowerCase())).map((o,i)=><Option key={`${o.value}-${i}`} value={o.value} text={o.label} disabled={o.disabled}><CodeName text={o.label}/></Option>)}</Combobox>;
}
