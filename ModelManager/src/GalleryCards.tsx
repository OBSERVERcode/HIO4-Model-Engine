import type {ReactNode} from 'react';
import {translate,uiLanguage,type UiLanguage} from './i18n';
import type {Row} from './api';
import IconFrame from './IconFrame';
import CodeName from './CodeName';

export type Languages=UiLanguage|'both';
export function LanguageOptions({value,change}:{value:Languages;change:(value:Languages)=>void}){
 return <span className="gallery-languages" role="group" aria-label={uiLanguage()==='en'?'Display languages':'显示语言'}>
   {(['zh','en'] as const).map(lang=><label key={lang}>
     <input type="checkbox" data-gallery-lang={lang} checked={value==='both'||value===lang} disabled={value===lang}
       onChange={event=>change(event.target.checked?'both':lang==='zh'?'en':'zh')}/>
     {lang==='zh'?'中文':'English'}
   </label>)}
 </span>;
}

type Names={zh:string;en:string};
export type GalleryGroup=Names&{key:string;code?:string;badge?:string;marks:ReactNode;rows:Row[]};
export type TileInfo=Names&{number?:string;marks:ReactNode;origin:ReactNode;icon?:string;tag:string};
export type Card=TileInfo&{model:Row;src?:string;flag?:string;year?:number;country:{short_zh:string;short_en:string}};

export function names(item:Names,language:Languages){
 const zh=item.zh.trim(),en=item.en.trim();
 const main=(language==='en'?en||zh:zh||en)||(language==='en'?'Unnamed':'未命名');
 return [main,language==='both'&&en&&en!==main?en:''];
}

export function GroupTitle({group,language}:{group:GalleryGroup;language:Languages}){
 const [main,sub]=names(group,language);
 return <>
   <strong><CodeName level={group.code==='X'?undefined:'III'} code={group.code} badge={group.badge}
     caption={<span className="gallery-caption">{main}{sub&&<small lang="en">{sub}</small>}</span>} trailing={group.marks}/></strong>
   <span className="gallery-rule"/><small>{group.rows.length} {language==='en'?(group.rows.length===1?'unit':'units'):'个单位'}</small>
 </>;
}

export function GalleryCard({card,language,choose,selected,children,check}:{
 check?:React.ReactNode;
 card:Card;language:Languages;choose?:()=>void;selected?:boolean;children:ReactNode;
}){
 const {model,number,tag,marks,origin,flag}=card;
 const [main,sub]=names(card,language);
 const local=(key:string)=>translate(key,language==='en'?'en':'zh');
 const [country,countryEn]=names({zh:card.country.short_zh,en:card.country.short_en},language);
 const detail=[main,sub,number,tag,country,countryEn,card.year,model.author||local('待填写')].filter(Boolean).join(' · ');
 return <div className="tile-wrap">
   <button type="button" className={'model-tile'+(selected?' unit-selected':'')} data-row-uid={choose?model.model_uid:undefined}
     title={detail} aria-pressed={selected} onClick={choose}>
     <span className="tile-heading"><span>{number||local('草稿')}</span><span className="tile-country" data-tile-country={tag}>{country} · {tag}{countryEn&&<small lang="en">{countryEn}</small>}</span></span>
     <IconFrame className="tile-image" flag={flag}>{children}</IconFrame>
     <span className="tile-title"><strong>{main}</strong>{marks}</span>
     {language==='both'&&<small className="tile-subtitle" lang="en">{sub}</small>}
     <span className="tile-details"><span>{card.year||'—'}</span><span>{model.author||local('待填写')}</span></span>
   </button>
   {check}{choose&&origin}
 </div>;
}
