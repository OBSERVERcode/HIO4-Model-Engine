import IconFrame from './IconFrame';
import {t as uiText,uiName} from './i18n';
import {useState} from 'react';
import {Button} from '@fluentui/react-components';
import {Add16Regular,Settings16Regular} from '@fluentui/react-icons';
import {sourceYear} from './flagYears';
import {CountryIdentity} from './CountryLanguage';
import {hostId} from './hostCatalog';
import {chain} from './TechnologyLinks';
import {canonical,enabledIcon,issue,mergedCard} from './GameBinding';

import {useProjectId,type State,type Row} from './api';
import names from './countryNames.json';
import './sharing.css';
import {CrossFields,ScopeRules} from './CrossRules';
import SourceCountry from './SourceCountry';
import {SharingDialog} from './SharingDialog';

export function recipients(rows:Row[]){
 const index=new Map<string,Row[]>();
 for(const d of rows){
   if(d.deleted||d.enabled===false||!d.game_tag)continue;
   if(!index.has(d.model_uid))index.set(d.model_uid,[]);
   index.get(d.model_uid)!.push(d);
 }
 return index;
}

export function sourceTag(state:State,m:Row){
 const f=state.families.find(x=>x.family_uid===m.family_uid);
 return state.countries.find(x=>x.country_uid===f?.country_uid)?.source_tag||'GEN';
}

// Project load/save enforces home use. Mirror it for unsaved source changes,
// including a move to a country that already has its own overrides.
function homeTag(state:State,model:Row){
 const origin=model._sourceChange?.tag||sourceTag(state,model);
 if(origin==='GEN'||model.registration_record?.类别==='海军通用池')return '';
 const tag=state.countries.find(c=>c.source_tag===origin)?.game_tag||origin;
 return tag==='GEN'?'':tag;
}

function recipientRows(state:State,model:Row):Row[]{
 const id=model.model_uid;
 const rows:Row[]=model._deployments??state.deployments.filter(d=>d.model_uid===id&&!d.deleted);
 const tag=homeTag(state,model);
 if(!tag||!model.enabled||model.deleted)return rows;
 const home=rows.find(r=>r.game_tag===tag);
 if(!home)return [...rows,{model_uid:id,game_tag:tag,enabled:true}];
 return home.enabled===false?rows.map(r=>r===home?{...r,enabled:true}:r):rows;
}

export function applyRecipients(state:State,model:Row){
 const id=model.model_uid;
 if(model._countryGroups){
   state.project.country_groups=model._countryGroups;
   delete model._countryGroups;
 }
 const edited=model._deployments!==undefined;
 const rows=recipientRows(state,model);
 delete model._game_tag;delete model._deployments;delete model._recipient;
 if(!edited&&rows.every(d=>d.binding_uid))return;
 const seen=new Set<string>();
 for(const d of rows){
   if(!/^[A-Z0-9_]+$/.test(d.game_tag)||seen.has(d.game_tag)||d.model_uid!==id)throw Error('使用国家无效或重复');
   seen.add(d.game_tag);
   const error=issue(d.game_card||{},state.icons);
   if(error)throw Error(d.game_tag+' · '+error);
 }
 state.deployments=state.deployments.filter(d=>d.model_uid!==id||d.deleted)
   .concat(rows.map(d=>d.binding_uid?d:{...d,binding_uid:crypto.randomUUID()}));
}

export function Flag({tag,project,year}:{tag:string;project:Row;year?:number}){
 return <CountryIdentity tag={tag} project={project} year={year} size="small"/>;
}

export function SharingPanel({state,model,update,updateRules,updateGroups,changeOrigin,source}:{changeOrigin:(value:Row|undefined)=>void;state:State;model:Row;update:(rows:Row[])=>void;updateRules:(rows:Row[])=>void;updateGroups:(groups:Row)=>void;source:()=>void}){
 const year=sourceYear(state,model);
 const uid=model.model_uid,original=sourceTag(state,model),origin=model._sourceChange?.tag||original;
 const host=hostId(state.project),project=useProjectId();
 const rows=recipientRows(state,model);
 const home=homeTag(state,model);
 const other=rows.filter(r=>r.game_tag!==home);
 const otherCount=other.filter(r=>r.enabled!==false).length;
 const showList=other.length>0||!!model.cross_rules?.length;
 const [active,pick]=useState<string>(model._recipient||'');
 const [dialog,setDialog]=useState(false);
 const [query,search]=useState('');
 const [confirm,remove]=useState('');
 const tags=Array.from(new Set<string>([...Object.keys(names),...state.countries.flatMap(c=>[c.source_tag,c.game_tag]),...(state.project.custom_countries||[]).map((c:Row)=>c.tag),...state.deployments.map(d=>d.game_tag)])).filter(t=>t&&/^[A-Z0-9]{3}$/.test(t)&&t!=='GEN'&&!rows.some(d=>d.game_tag===t)).sort();
 const d=rows.find(d=>d.game_tag===active);
 const domestic=!!home&&active===home;
 const override=canonical(d?.game_card||{});
 const icons=state.icons.filter(enabledIcon);
 const icon=icons.find(i=>i.icon_uid===override.icon);
 const routeIds=[model.route_uid,...(model.route_uids||[])];
 const routes=state.routes.filter(r=>routeIds.includes(r.route_uid)&&r.archetype);
 const pins=d?.tech_choices?.[host]||{};
 const patch=(extra:Row)=>update(rows.map(item=>item===d?{...item,...extra}:item));
 const setCard=(extra:Row)=>patch({game_card:Object.fromEntries(Object.entries({...override,...extra}).filter(([,v])=>v!==''&&v!=null))});
 const choose=(tag:string)=>{pick(tag);remove('');search('')};
 const record=model.registration_record;
 const defaults=record?.类别==='海军通用池'?{
   mode:'models',
   sub_units:record.定位依据?.match(/sub_units\s*=\s*\{([^}]*)\}/)?.[1].trim()||''
 }:{};
 const groups=model._countryGroups??state.project.country_groups??{};
 function add(countries:string[],settings:Row,rules:Row[],edited:Row){
   if(edited!==groups)updateGroups(edited);
   if(countries.length)update([...rows,...countries.map(game_tag=>({binding_uid:crypto.randomUUID(),model_uid:uid,game_tag,enabled:true,cross:{...settings}}))]);
   if(rules.length)updateRules([...(model.cross_rules||[]),...rules]);
   if(countries.length||rules.length)choose(countries[0]||'');
   setDialog(false);
 }
 const inherited=mergedCard(model.game_card);
 const factTitle=model.reality_fact?.model;
 const sameTitle=typeof factTitle==='string'&&factTitle.toLowerCase()===model.name_en?.toLowerCase();
 const included=d?.cross?.enabled??true;
 return <section className="country-share">
   <div className="share-body">
     {Array.isArray(model.reality_fact?.countries)&&model.reality_fact.countries.length>0&&
       <div className="share-head" data-reality-country>
         <strong>{uiText("现实研制国")}</strong>
         <span>{model.reality_fact.countries.map((country:string)=>uiText(country)).join(" / ")}</span>
         <small>{uiName({name_en:factTitle,name_zh:sameTitle?model.name_zh:undefined})}{model.reality_fact.year ? " · "+model.reality_fact.year : ""}</small>
       </div>}
     <div className="share-head"><strong>{uiText("来源国家")}</strong><CountryIdentity tag={origin} project={state.project} year={year}/>
       <div className="source-actions">
         <SourceCountry state={state} model={model} original={original} change={changeOrigin}/>
         {home&&rows.some(r=>r.game_tag===home)&&
           <Button size="small" icon={<Settings16Regular/>} data-domestic-settings aria-expanded={domestic}
             title={uiText("来源国配置")} aria-label={uiText("来源国配置")} onClick={()=>choose(domestic?'':home)}/>}
           <Button size="small" icon={<Add16Regular/>} data-add-country title={uiText("添加使用国家")}
             aria-label={uiText("添加使用国家")} onClick={()=>setDialog(true)}/>
       </div>
       {model._recipient&&<Button size="small" data-source-country onClick={source}>{uiText("源型号")}</Button>}
     </div>
     {showList&&<div className="share-head" data-recipient-count={otherCount}>
       <strong>{home?uiText("其他使用国家"):uiText("使用国家")}</strong>
       <small>{otherCount} {uiText("国 ·")} {model.cross_rules?.length||0} {uiText("条范围规则")}</small></div>}
     {dialog&&<SharingDialog year={year} home={home} groupData={groups} state={state} tags={tags} rows={rows} defaults={defaults} close={()=>setDialog(false)} apply={add}/>}
     {other.length>0&&<div className="share-list">{other.map(item=><button key={item.game_tag} type="button" data-share-tag={item.game_tag} aria-pressed={item===d} onClick={()=>choose(item===d?'':item.game_tag)}>
       <CountryIdentity tag={item.game_tag} project={state.project} year={year}/>
       <small>{item.enabled===false?uiText('停用'):Object.keys(item.game_card||{}).length||Object.values(item.tech_choices||{}).some(x=>Object.keys(x as Row).length)?uiText('独立配置'):uiText('跟随源型号')}</small>
     </button>)}</div>}
     {!!model.cross_rules?.length&&<ScopeRules groupData={groups} rules={model.cross_rules} update={updateRules}/>}
     {d&&<div className="share-fields" data-sharing={active}>
       <div className="share-head">{!domestic&&<CountryIdentity tag={active} project={state.project} year={year}/>}<strong>{domestic?uiText("来源国配置"):uiText("独立配置")}</strong>
       {!domestic&&<label><input type="checkbox" checked={d.enabled!==false} onChange={e=>patch({enabled:e.target.checked})}/>{uiText("启用")}</label>}</div>
       <small>{uiText("仅对")} {active} {uiText("生效。留空跟随源型号，游戏界面中的单档覆盖优先。")}</small>
       {(['zh','en','key'] as const).map(k=><label key={k}>{k==='zh'?uiText("简中名称"):k==='en'?uiText('英文名称'):uiText('本地化键')}
         <input data-share-name={k} value={override[k]||''} placeholder={k==='key'?uiText("可选，优先使用此键"):inherited[k]||model['name_'+k]} onChange={e=>setCard(k==='key'?{key:e.target.value}:{[k]:e.target.value,key:''})}/>
       </label>)}
       <label>{uiText("国家图标")}<input placeholder={uiText("筛选图标文件")} type="search" value={query} onChange={e=>search(e.target.value)}/>
         <select aria-label={uiText("国家图标")} value={override.icon||''} onChange={e=>setCard({icon:e.target.value})}>
          <option value="">{uiText("跟随源型号")}</option><option value="原版">{uiText("宿主默认")}</option>
          {icons.filter(i=>i===icon||i.relative_path.toLowerCase().includes(query.toLowerCase().trim())).map(i=><option key={i.icon_uid} value={i.icon_uid}>{i.game_tag} · {i.relative_path.split('/').pop()}</option>)}
         </select></label>
       {icon?.resource_uid&&<IconFrame><img alt={uiText("国家图标预览")} src={'/api/resource?project='+encodeURIComponent(project)+'&uid='+encodeURIComponent(icon.resource_uid)+'&preview=1'}/></IconFrame>}
       {routes.map(r=>{
         const role=r.archetype,tiers:Row[]=chain(state,r).tiers||[];
         if(!tiers.length)return null;
         return <label key={role}>{uiText("科技定位 ·")} {r.name||role}
          <select data-share-tech={role} value={pins[role]||''} onChange={e=>{
             const copy={...pins};
             if(e.target.value)copy[role]=e.target.value;else delete copy[role];
             patch({tech_choices:{...d.tech_choices,[host]:copy}});
          }}>
           <option value="">{uiText("跟随源型号")}</option>
           {tiers.map(t=><option key={t.technology+'/'+t.equipment} value={t.technology+'/'+t.equipment}>{t.year} · {t.equipment} · {t.technology}</option>)}
          </select></label>
       })}
       {!domestic&&active!=='GEN'&&<div className="cross-scopes">
         <label><input type="checkbox" data-cross-enabled checked={included} onChange={e=>patch({cross:{...d.cross,enabled:e.target.checked}})}/> {uiText("纳入 0.9.27 跨国导出")}</label>
         {included&&<CrossFields fixed value={d.cross||{}} change={cross=>patch({cross})}/>}
       </div>}
       <div className="share-head"><Button size="small" onClick={()=>patch({game_card:{},tech_choices:{...d.tech_choices,[host]:{}}})}>{uiText("恢复跟随")}</Button>
         {!domestic&&<Button size="small" data-unshare onClick={()=>{
           if(confirm!==active){remove(active);return;}
           update(rows.filter(r=>r!==d));choose('');
         }}>{confirm===active?uiText("确认移除")+active:uiText("移除引用")}</Button>}</div>
       {!domestic&&confirm===active&&<small>{uiText("只移除此国的使用关系与独立配置，保留源型号。保存后生效。")}</small>}
     </div>}
   </div>
 </section>
}
