import CodeName from './CodeName';
import {countryInfo,countryShortName,countryLabel} from './countries';
import type {Row} from './api';
import {t} from './i18n';
import {createContext,useContext} from 'react';
import {Field} from '@fluentui/react-components';
import Select from './SearchSelect';
export const CountryLanguageContext=createContext<{language:'zh'|'en';setLanguage:(v:'zh'|'en')=>void}>({language:'zh',setLanguage:()=>{}});
export function CountryLanguageSettings(){const {language,setLanguage}=useContext(CountryLanguageContext);return <Field label={t("国家名称语言")}><Select value={language} onChange={e=>setLanguage(e.target.value as 'zh'|'en')}><option value="zh">{t("中文 · TAG 中文")}</option><option value="en">English · TAG English</option></Select></Field>;}

export function CountryIdentity({tag,project,size='large'}:{tag:string;project?:Row;size?:'large'|'small'}){
 const {language}=useContext(CountryLanguageContext);
 const info=countryInfo(tag,project);
 const code=tag==='all'?'ALL':tag;
 const name=countryShortName(tag,project,language);
 return <span data-country-tag={tag} className={'country-identity country-'+size} title={countryLabel(tag,language,project)}>
   <img className="country-flag" src={info.image} alt=""/>
   {size==='small'?<><span className="country-tag">{code}</span><span className="country-short">{name}</span></>
      :<CodeName code={code} name={name}/>}
 </span>;
}
