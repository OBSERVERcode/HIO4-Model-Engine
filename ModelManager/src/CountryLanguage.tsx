import {useFlagYears} from './FlagYearSettings';
import CodeName from './CodeName';
import {countryInfo} from './countries';
import type {Row} from './api';
import {t} from './i18n';
import {createContext,useContext} from 'react';
import {Field} from '@fluentui/react-components';
import Select from './SearchSelect';
export const CountryLanguageContext=createContext<{language:'zh'|'en';setLanguage:(v:'zh'|'en')=>void}>({language:'zh',setLanguage:()=>{}});
export function CountryLanguageSettings(){const {language,setLanguage}=useContext(CountryLanguageContext);return <Field label={t("国家名称语言")}><Select value={language} onChange={e=>setLanguage(e.target.value as 'zh'|'en')}><option value="zh">{t("中文 · TAG 中文")}</option><option value="en">English · TAG English</option></Select></Field>;}

export function CountryIdentity({tag,project,year,size='large'}:{tag:string;project?:Row;year?:number;size?:'large'|'small'}){
 const {language}=useContext(CountryLanguageContext);
 const flagYear=useFlagYears()?year:undefined;
 const info=countryInfo(tag,project,flagYear);
 const code=tag==='all'?'ALL':tag;
 const name=language==='zh'?info.short_zh:info.short_en;
 return <span data-country-tag={tag} className={'country-identity country-'+size} data-flag-year={flagYear} title={(tag==='all'?'':tag+' ')+info[language]+(flagYear?' · '+flagYear:'')}>
   <img className="country-flag" src={info.image} alt=""/>
   {size==='small'?<><span className="country-tag">{code}</span><span className="country-short">{name}</span></>
      :<CodeName code={code} caption={name}/>}
 </span>;
}
