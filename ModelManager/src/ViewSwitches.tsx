import {useRef,useState} from 'react';
import type {ModelView} from './modelPosition';
import {uiLanguage} from './i18n';

function Choice({caption,options,right,change,country=false}:{
 caption:string;options:[string,string];right:boolean;change:(right:boolean)=>void;country?:boolean;
}){
 const start=useRef<number|null>(null);
 const moved=useRef(false);
 const [drag,setDrag]=useState<boolean>();
 return <div className="view-choice" role="group" aria-label={caption}>
    <span>{caption}</span>
    <div className="view-track" data-right={drag??right}
      onPointerDown={e=>{
        if(!e.isPrimary||e.button!==0)return;
        start.current=e.clientX;moved.current=false;
        (e.target as HTMLElement).setPointerCapture(e.pointerId);
      }}
      onPointerMove={e=>{
        if(!e.isPrimary||start.current===null||Math.abs(e.clientX-start.current)<3&&!moved.current)return;
        const rect=e.currentTarget.getBoundingClientRect();
        moved.current=true;setDrag(e.clientX>=rect.left+rect.width/2);
      }}
      onPointerUp={e=>{
        if(!e.isPrimary||start.current===null)return;
        if(moved.current){
          const rect=e.currentTarget.getBoundingClientRect();
          change(e.clientX>=rect.left+rect.width/2);
        }
        start.current=null;setDrag(undefined);
      }}
      onPointerCancel={()=>{start.current=null;moved.current=false;setDrag(undefined)}}
      onKeyDown={e=>{
        if(e.key!=='ArrowLeft'&&e.key!=='ArrowRight')return;
        e.preventDefault();
        const next=e.key==='ArrowRight';
        change(next);e.currentTarget.querySelectorAll('button')[Number(next)]?.focus();
      }}>
      {options.map((label,i)=><button key={label} type="button"
        data-view={country?undefined:i?'game':'reality'} data-country-view={country?i?'usage':'source':undefined}
        aria-pressed={right===!!i} data-highlight={(drag??right)===!!i}
        onClick={e=>{if(!e.detail||!moved.current)change(!!i);moved.current=false}}>{label}</button>)}
    </div>
 </div>
}
export default function ViewSwitches({mode,usage,position,countries}:{
 mode:ModelView;usage:boolean;position:(mode:ModelView)=>void;countries:(value:boolean)=>void;
}){
 const en=uiLanguage()==='en';
 return <div className="view-levels" lang={en?'en':'zh'}>
   <Choice caption={en?'Role':'定位'} options={en?['Real','Game']:['现实','游戏']}
     right={mode==='game'} change={value=>position(value?'game':'reality')}/>
   <Choice country caption={en?'Country':'国家'} options={en?['Source','User']:['来源','使用']}
     right={usage} change={countries}/>
 </div>;
}

