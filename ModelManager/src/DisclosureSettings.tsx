import {t} from './i18n';
import {createContext,useContext,useEffect,useState} from 'react';
import {Switch} from '@fluentui/react-components';
export const DisclosureContext=createContext({single:true,multiRoles:false,setMultiRoles:(_value:boolean)=>{}});
type Entry={key:string;parent:string};
export function useDisclosure(initial:string[]|(()=>Entry[])=[],exclusive?:(parent:string)=>boolean){
 const {single}=useContext(DisclosureContext);
 const [opened,setOpened]=useState(()=>typeof initial==='function'?initial():initial.map(key=>({key,parent:'root'})));
 const limit=exclusive??(()=>single);
 const latest=new Map<string,string>();
 for(const {key,parent} of opened)if(limit(parent))latest.set(parent,key);
 const effective=new Set(opened.filter(r=>!latest.has(r.parent)||latest.get(r.parent)===r.key).map(r=>r.key));
 const isOpen=(key:string)=>effective.has(key);
 const toggle=(key:string,parent='root')=>setOpened(old=>isOpen(key)?old.filter(r=>r.key!==key):
   [...old.filter(r=>r.key!==key&&(!limit(parent)||r.parent!==parent)),{key,parent}]);
 return {isOpen,toggle,setOpened};
}
export function DisclosureSettings(){
 const {multiRoles,setMultiRoles}=useContext(DisclosureContext);
 return <div className="card" data-role-preference>
   <strong>{t("折叠行为")}</strong>
   <p>{t("关闭时，同组 III 级定位一次显示一个。IV 级系列和 V 级家族始终可以同时展开多个。")}</p>
   <Switch label={t("允许多选 III 级定位")} checked={multiRoles} onChange={(_,d)=>setMultiRoles(d.checked)}/>
 </div>;
}
export function NativeDisclosureSync(){const {single}=useContext(DisclosureContext);useEffect(()=>{
 if(!single)return;
 const closeSiblings=(item:HTMLDetailsElement)=>{for(const sibling of item.parentElement?.children||[])if(sibling!==item&&sibling instanceof HTMLDetailsElement)sibling.open=false;};
 const listener=(event:Event)=>{if(event.target instanceof HTMLDetailsElement&&event.target.open)closeSiblings(event.target);};
 document.addEventListener('toggle',listener,true);
 const seen=new Set<Element>();document.querySelectorAll('details[open]').forEach(item=>{if(item.parentElement&&seen.has(item.parentElement))(item as HTMLDetailsElement).open=false;else if(item.parentElement)seen.add(item.parentElement);});
 return()=>document.removeEventListener('toggle',listener,true);
 },[single]);return null;}
