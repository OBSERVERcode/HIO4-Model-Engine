import {savePreference} from './preferences';
import {useSyncExternalStore} from 'react';
import {useUiLanguage,uiLanguage} from './i18n';
import './displayMode.css';

const key='manager.advanced';
const change='manager-display-change';
function subscribe(refresh:()=>void){
 window.addEventListener(change,refresh);
 window.addEventListener('storage',refresh);
 return ()=>{window.removeEventListener(change,refresh);window.removeEventListener('storage',refresh)};
}
export function useAdvanced(){
 return useSyncExternalStore(subscribe,()=>localStorage.getItem(key)==='1');
}
export function DisplayToggle(){
 const active=useAdvanced(),en=useUiLanguage()==='en';
 const label=en?(active?'Return to compact mode':'Advanced mode'):(active?'返回简洁模式':'高级模式');
 return <button type="button" className="display-toggle" aria-label={label} title={label} aria-pressed={active}
  onClick={()=>{savePreference(key,active?'0':'1');window.dispatchEvent(new Event(change))}}>!{active&&<span>{en?'Advanced':'高级模式'}</span>}</button>;
}

export const captions=['','科技名称','科技描述','生产设计名','装备类型名','装备定位','型号名称','设计预填名'];
const labels:Record<string,string>={archetype:'装备族',technology:'科技',equipment:'具体装备',parent:'父级装备',visual_level:'可视等级',weight:'模型权重',icons_weight:'图标权重',icons:'图标库',base:'基础装备',unit:'单位',role:'装备定位'};
captions.forEach((label,i)=>{if(i)labels['Name'+i]=label});
export function fieldText(id:string){
 return uiLanguage()==='en'?id:labels[id]+' '+id;
}
export function FieldLabel({id}:{id:string}){
 const en=useUiLanguage()==='en';
 return <span className="field-label">{!en&&labels[id]+' '}<code>{id}</code></span>;
}
