import {useState,useSyncExternalStore} from 'react';
import {Switch} from '@fluentui/react-components';
import {t,uiLanguage} from './i18n';
import {countryInfo} from './countries';

declare global { interface Window { desktopFlagYears?:{load:()=>Promise<boolean>;save:(value:boolean)=>Promise<void>} } }

const key='hio4-flag-years';
let enabled=false;
const listeners=new Set<()=>void>();
function subscribe(listener:()=>void){
 listeners.add(listener);
 return ()=>{listeners.delete(listener)};
}
export const flagYearsEnabled=()=>enabled;
export const useFlagYears=()=>useSyncExternalStore(subscribe,flagYearsEnabled);

export async function initializeFlagYears(){
 try{
   enabled=window.desktopFlagYears?await window.desktopFlagYears.load():localStorage.getItem(key)==='true';
 }catch{enabled=false}
}

export default function FlagYearSettings(){
 const active=useFlagYears();
 const [busy,lock]=useState(false),[error,fail]=useState(false);
 async function change(value:boolean){
   lock(true);fail(false);
   try{
     if(window.desktopFlagYears)await window.desktopFlagYears.save(value);
     else localStorage.setItem(key,String(value));
     enabled=value;
     listeners.forEach(fn=>fn());
   }catch{fail(true)}finally{lock(false)}
 }
 return <div className="card" data-flag-years>
   <Switch data-year-toggle checked={active} disabled={busy} onChange={(_,d)=>void change(d.checked)}
     label={<strong>{t('按年份显示国旗和国名')}</strong>}/>
   <p>{t('按型号服役起始年显示来源国旗与国名，缺失时使用家族年份。无对应规则时保留原值。适用于所有项目，宫格长图可以单独选择。')}</p>
   <div style={{display:'flex',gap:20,flexWrap:'wrap'}}>
    {([['PRC',1949],['GER',1949],['SOV',1991]] as const).map(([tag,y])=>
      <span key={tag} style={{display:'inline-flex',alignItems:'center',gap:7}}>
       <img width="28" height="18" src={countryInfo(tag,undefined,active?y:undefined).image} alt=""/>
       {tag} · {y} · {countryInfo(tag,undefined,active?y:undefined)[uiLanguage()==='en'?'short_en':'short_zh']}
      </span>)}
   </div>
   {error&&<p role="alert">{t('国旗偏好保存失败，请重试。')}</p>}
 </div>;
}
