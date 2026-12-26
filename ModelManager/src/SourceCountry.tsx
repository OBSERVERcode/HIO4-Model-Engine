import {useId,useContext,useState} from 'react';
import {Button,Dialog,DialogActions,DialogBody,DialogContent,DialogSurface,DialogTitle} from '@fluentui/react-components';
import {Edit16Regular} from '@fluentui/react-icons';
import {useFlagYears} from './FlagYearSettings';
import {sourceYear} from './flagYears';
import {CountryIdentity,CountryLanguageContext} from './CountryLanguage';
import {countryInfo,countryLabel,displayCountryTags} from './countries';
import {t} from './i18n';
import {uid,type Row,type State} from './api';

type Props={state:State;model:Row;original:string;change:(value:Row|undefined)=>void};

export default function SourceCountry({state,model,original,change}:Props){
 const [open,setOpen]=useState(false);
 const tag=model._sourceChange?.tag||original;
 return <>
  <Button size="small" icon={<Edit16Regular/>} data-edit-origin title={t("编辑来源国家")} aria-label={t("编辑来源国家")} onClick={()=>setOpen(true)}/>
  {open&&<Picker state={state} model={model} original={original} current={tag} close={()=>setOpen(false)} change={change}/>}
 </>;
}

function Picker({state,model,original,current,close,change}:Props&{current:string;close:()=>void}){
 const year=useFlagYears()?sourceYear(state,model):undefined;
 const {language}=useContext(CountryLanguageContext);
 const group=useId();
 const [query,search]=useState('');
 const [tag,pick]=useState(current);
 const others=state.models.filter(m=>!m.deleted&&m.family_uid===model.family_uid&&m.model_uid!==model.model_uid);
 const [scope,setScope]=useState<string>(model._sourceChange?.scope||(others.length?'':'model'));
 const tags=[...new Set<string>(['GEN',...state.countries.map(c=>c.source_tag),...displayCountryTags,
   ...(state.project.custom_countries||[]).map((c:Row)=>c.tag)])];
 const q=query.trim().toLowerCase();
 const visible=tags.filter(code=>{
   const c=countryInfo(code,state.project,year);
   return [countryLabel(code,'zh',state.project),countryLabel(code,'en',state.project),code,c.zh,c.en,c.short_zh,c.short_en].some(s=>s.toLowerCase().includes(q));
 }).sort((a,b)=>Number(b===current)-Number(a===current)||Number(b==='GEN')-Number(a==='GEN')||a.localeCompare(b));
 function apply(){
   change(tag===original?undefined:{tag,scope,new_family_uid:uid()});
   close();
 }
 return <Dialog open onOpenChange={(_,v)=>{if(!v.open)close()}}>
  <DialogSurface className="dialog-long sharing-dialog origin-picker" data-origin-picker>
   <DialogBody>
    <DialogTitle>{t("编辑来源国家")}</DialogTitle>
    <DialogContent>
     <div className="origin-summary"><CountryIdentity tag={original} project={state.project} year={year}/>
      {tag!==original&&<><span aria-hidden="true">→</span><CountryIdentity tag={tag} project={state.project} year={year}/></>}
     </div>
     <div className="sharing-search"><input type="search" autoFocus aria-label={t("搜索国家名称或代码")} placeholder={t("搜索国家名称或代码")} value={query} onChange={e=>search(e.target.value)}/></div>
     <div className="sharing-checks origin-options">
      {visible.map(code=><label key={code} title={code+' '+countryInfo(code,state.project,year)[language]}>
       <input type="radio" name={group+'-origin-tag'} data-origin-option={code} checked={tag===code} onChange={()=>pick(code)}/>
       <CountryIdentity tag={code} project={state.project} year={year}/>
      </label>)}
      {!visible.length&&<small>{t("未找到匹配的国家")}</small>}
     </div>
     {!!others.length&&tag!==original&&<div className="origin-scope">
      <label><input type="radio" name={group+'-origin-scope'} checked={scope==='model'} onChange={()=>setScope('model')}/> {t("仅此型号，移出原家族并独立为基础型号")}</label>
      <label><input type="radio" name={group+'-origin-scope'} checked={scope==='family'} onChange={()=>setScope('family')}/> {t("整个型号家族，共 {0} 个型号",others.length+1)}</label>
     </div>}
     <p className="sharing-tip">{t("启用的型号始终供来源国使用。保存后保留原使用国家和各国配置。")}</p>
    </DialogContent>
    <DialogActions>
     <Button onClick={close}>{t("取消")}</Button>
     <Button appearance="primary" data-apply-origin disabled={tag===original?current===original:!scope} onClick={apply}>{t("应用")}</Button>
    </DialogActions>
   </DialogBody>
  </DialogSurface>
 </Dialog>
}
