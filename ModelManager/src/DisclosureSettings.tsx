import {t} from './i18n';
import {createContext,useContext,useEffect,useState} from 'react';
import {Switch} from '@fluentui/react-components';
export const DisclosureContext=createContext({single:true,setSingle:(_value:boolean)=>{}});
export function useDisclosure(initial:string[]|(()=>{key:string;parent:string}[])=[]){
 const {single}=useContext(DisclosureContext);
 const [opened,setOpened]=useState(()=>typeof initial==='function'?initial():initial.map(key=>({key,parent:'root'})));
 const effective=single?opened.filter((r,i)=>!opened.slice(i+1).some(next=>next.parent===r.parent)):opened;
 const isOpen=(key:string)=>effective.some(r=>r.key===key);
 const toggle=(key:string,parent='root')=>setOpened(old=>isOpen(key)?old.filter(r=>r.key!==key):[...old.filter(r=>r.key!==key&&(!single||r.parent!==parent)),{key,parent}]);
 return {isOpen,toggle};
}
export function DisclosureSettings(){const {single,setSingle}=useContext(DisclosureContext);return <div className="card"><strong>{t("折叠行为")}</strong><p>{t("适用于国家、模型层级、两种定位和其他可折叠区域。")}</p><Switch label={t("同级只展开一个类别")} checked={single} onChange={(_,d)=>setSingle(d.checked)}/></div>;}
export function NativeDisclosureSync(){const {single}=useContext(DisclosureContext);useEffect(()=>{
 if(!single)return;
 const closeSiblings=(item:HTMLDetailsElement)=>{for(const sibling of item.parentElement?.children||[])if(sibling!==item&&sibling instanceof HTMLDetailsElement)sibling.open=false;};
 const listener=(event:Event)=>{if(event.target instanceof HTMLDetailsElement&&event.target.open)closeSiblings(event.target);};
 document.addEventListener('toggle',listener,true);
 const seen=new Set<Element>();document.querySelectorAll('details[open]').forEach(item=>{if(item.parentElement&&seen.has(item.parentElement))(item as HTMLDetailsElement).open=false;else if(item.parentElement)seen.add(item.parentElement);});
 return()=>document.removeEventListener('toggle',listener,true);
 },[single]);return null;}
