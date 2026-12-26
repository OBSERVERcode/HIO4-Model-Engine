import {uiLanguage} from './i18n';
import type {Row} from './api';

export function projectSearch(records?:Row[]){
 return records?.length?['特殊项目','Special project',...records.flatMap(p=>[p.project,p.equipment])].join(' '):'';
}

export default function SpecialProjectMark({records,category=false}:{records?:Row[];category?:boolean}){
 if(!records?.length)return null;
 const en=uiLanguage()==='en';
 const label=category?(en?'Includes special projects':'含特殊项目'):(en?'Special project':'特殊项目');
 const names=[...new Set(records.map(p=>p.project))];
 return <span className="special-project-mark" role="img" aria-label={label} title={[label,...names].join(' · ')}>
   <SpecialProjectIcon/>
 </span>;
}

export function SpecialProjectIcon(){
 return <svg width="15" height="15" viewBox="0 0 16 16" aria-hidden="true" style={{verticalAlign:'-2px',marginInlineStart:4,flexShrink:0}}>
     <path d="M5.5 1.75h5M6.5 2v4L2.6 12.1a1.4 1.4 0 0 0 1.2 2.15h8.4a1.4 1.4 0 0 0 1.2-2.15L9.5 6V2" fill="none" stroke="#2989ed" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
     <path d="M5 9.3q1.5-.8 3 0t3 0l2 3.5-.5 1h-9l-.5-1z" fill="#2989ed"/>
     <circle cx="6" cy="11.5" r=".85" fill="white"/>
   </svg>;
}
