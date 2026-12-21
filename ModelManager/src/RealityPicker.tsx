import {t} from './i18n';
import {realityRoleLabel} from './realityRoles';
import {selectPositioning} from './SearchSelect';
import { useState } from 'react';
import { Combobox, Field, Option } from '@fluentui/react-components';
import { realityRoles } from './realityRoles';
export default function RealityPicker({value,onChange,major,extra=[],label='现实定位'}:{extra?:any[];value:string;onChange:(id:string)=>void;major?:string;label?:string}){
 const roles=[...realityRoles,...extra];
 const [query,setQuery]=useState('');const current=roles.find(r=>r.id===value);
 const options=roles.filter(r=>(!major||major==='all'||r.major===major)&&`${r.id} ${r.code||''} ${r.group||''} ${r.name} ${r.en}`.toLowerCase().includes(query.toLowerCase()));
 return <Field label={label}><Combobox positioning={selectPositioning} listbox={{style:{maxHeight:320,overflowY:'auto'}}} placeholder={t("输入中文或英文搜索定位")} value={query||(current?`${current.code||current.id.toUpperCase()} ${realityRoleLabel(current)}`:'')} selectedOptions={value?[value]:[]} onChange={e=>setQuery(e.target.value)} onOptionSelect={(_,d)=>{if(d.optionValue){onChange(d.optionValue);setQuery('');}}}>{options.map(r=><Option key={r.id} value={r.id} text={`${r.code||r.id.toUpperCase()} ${realityRoleLabel(r)}`}>{r.code||r.id.toUpperCase()} {realityRoleLabel(r)}</Option>)}</Combobox></Field>;
}
