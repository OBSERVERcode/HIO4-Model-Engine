import {t as uiText} from './i18n';
import {captions,fieldText,useAdvanced} from './DisplayMode';
import {useState} from 'react';
import type {Row} from './api';
import type {Tier} from './GameBinding';

export {captions};
function sourceNote(value=''){
 return value.split(' · ').map(label=>uiText(label)).join(' · ');
}
type Ref={key:string;code:string;path:string;value?:string;note:string;short?:string};
type Scope={titleWork?:string;followProduction?:boolean;autoTitle?:string;overrides:Row;tier:Tier;base:Tier;tech:Tier[];tag:string;lang:'zh'|'en';translations:Record<string,Record<string,Row>>;
    settings:Row;production:Row;subtitle:Row;model:string;groups:Map<string,string[]>;cardIds:Record<string,string>;
    modelKey:(uid:string,slot:string)=>string;config:(slot:string)=>Row;simple:boolean;hasPreset:boolean};

// A number describes a localisation key in this technology, never the translated string.
// Reserve the base keys first so a reference to the equipment name keeps its number.
export function resolveNames(p:Scope){
 const {tier:t,base,tag,lang,translations,cardIds}=p;
 const lookup=(k:string)=>Object.hasOwn(translations[lang],k)?translations[lang][k]:undefined;
 const active=(k:string)=>!!p.overrides[k]?.[lang]?.trim()||!!lookup(k);
 const exists=(k:string)=>!!lookup(k)||Object.hasOwn(translations.en,k);
 const suffix=String(t.number).padStart(2,'0');
 const registry=new Map<string,Ref>();
 const counts=new Map<number,number>();
 function resolveText(key:string,language=lang,original=false){
    const read=(k:string)=>{
       const value=!original&&p.overrides[k]?.[language]?.trim();
       return value?{text:value,file:k===p.autoTitle?'装备定位 [年份]':'项目名称覆盖'}:translations[language][k];
    };
    let note='';
    const chain=[key];
    const hit=read(key);
    let value=hit?.text as string|undefined;
    while(value){
      const target=/^\$([\w.-]+)\$$/.exec(value)?.[1];
      if(!target)break;
      if(chain.includes(target)||chain.length>=12){note='引用循环或层级过深';value=undefined;break;}
      chain.push(target);value=read(target)?.text;
    }
    const path=chain.join(' → ');
    return {hit,chain,path,value,note};
 }
 function register(part:number,key:string,note=''):Ref{
    if(!key)return {key:'',code:'',path:'',note:note||'未确认本地化键'};
    const previous=registry.get(key);
    if(previous)return previous;
    const index=(counts.get(part)||0)+1;
    counts.set(part,index);
    const code='Name'+part+suffix+(index>1?'-'+index:'');
    const {chain,hit,path,value,note:problem}=resolveText(key);
    if(problem)note=problem;
    const short=key.endsWith('_short')?'短名':chain.some(k=>k.endsWith('_short'))?'引用短名':undefined;
    const ref={key,code,path,value,short,note:note||hit?.file||(exists(key)?'当前语言缺少译文':'未找到宿主译文')};
    registry.set(key,ref);
    return ref;
 }
 const role=(r:Tier)=>r.names.roles.find(k=>lookup(k))||r.names.roles.find(exists)||'';
 const hostKey=(key:string)=>{
    if(!key)return '';
    const country=tag+'_'+key;
    return active(country)?country:active(key)?key:exists(country)?country:key;
 };
 const rows=[...p.tech].sort((a,b)=>Number(a.equipment!==a.base)-Number(b.equipment!==b.base)||a.equipment.localeCompare(b.equipment));
 const chosenKey=(setting?:Row)=>setting?.mode==='key'?setting.key?.trim():'';
 // An explicit replacement takes the slot of the original. Inactive keys never consume a suffix.
 if(!chosenKey(p.settings.名称)&&p.settings.名称?.mode!=='自动')register(1,base.technology);
 if(!chosenKey(p.settings.描述)&&p.settings.描述?.mode!=='自动')register(2,base.technology+'_desc');
 for(const r of rows)register(5,role(r));
 for(const r of rows)register(7,hostKey(r.names.prefill));
 const modelRefs=new Map<string,Ref>();
 const modelAt=(slot:string,uid:string)=>modelRefs.get(slot+'/'+uid)||register(6,'','尚未指定型号');
 const forModel=(uid:string)=>modelAt(t.equipment,uid);
 const defaultUid=(slot:string)=>p.config(slot).默认||p.groups.get(slot)?.[0]||'';
 for(const r of rows){
    const id=r.equipment;
    for(const uid of p.groups.get(id)||[]){
        const key=p.modelKey(uid,id);
        const generated=cardIds[uid]?'H4MM_'+tag+'_'+id+'_'+cardIds[uid]:'';
        modelRefs.set(id+'/'+uid,register(6,key||generated,key?'项目引用键':'型号导出键'));
    }
 }
 function configured(part:number,setting:Row|undefined,key:string,note='',slot=base.equipment){
    if(chosenKey(setting))return register(part,chosenKey(setting),'项目引用键');
    if(part!==1&&setting?.mode==='自动'&&defaultUid(slot))return modelAt(slot,defaultUid(slot));
    if(setting?.mode==='text'&&part===3){
       if(!p.hasPreset&&p.titleWork)return register(part,'H4_N3_'+p.titleWork+'_'+(tag==='*'?'ALL':tag)+'_'+slot,'空白生产卡独立名称');
       return register(part,'H4_BASE_'+tag+'_'+slot,'生产设计名覆盖键');
    }
    return register(part,key,note);
 }
 const types=new Map<string,Ref>();
 for(const r of rows){
    const opt=r.equipment===t.equipment?p.subtitle.副标题:p.config(r.equipment).生产?.副标题;
    types.set(r.equipment,configured(4,opt,r.equipment,'',r.equipment));
 }
 const type=types.get(t.equipment)!;
 const technology=configured(1,p.settings.名称,base.technology);
 const description=configured(2,p.settings.描述,base.technology+'_desc');
 const productions=new Map<string,Ref>();
 for(const r of rows){
    if(r.base!==r.equipment&&r.equipment!==base.equipment)continue;
    const id=r.equipment, primary=id===base.equipment;
    const key=hostKey(id);
    const preset=primary&&p.hasPreset;
    const setting=primary?p.production.名称:p.config(id).生产?.名称;
    const auto=!preset&&(!setting?.mode||['定位年份','自动'].includes(setting.mode))&&r.production_defaults?.[lang];
    const follow=!preset&&setting?.mode==='跟随科研'||auto&&p.followProduction;
    productions.set(id,follow?technology:configured(3,auto?{mode:'text'}:setting,preset?'':key,preset?'项目预设没有指定键':'宿主生产名候选，具名设计优先',id));
 }
 const production=productions.get(base.equipment)!;
 const position=register(5,role(t));
 const prefill=register(7,hostKey(t.names.prefill));
 const model=forModel(p.model);
 const refs=[register(0,''),technology,description,production,type,position,model,prefill];
 const visible=refs.map((_,i)=>i).filter(i=>i>0&&!(p.simple&&(i===5||i===7))&&(i!==7||!!prefill.key));
 // Assign an ID per real key, after full names. Discover both languages even if
 // a local override has replaced an alias in the active preview.
 const shortFields=new Map<string,{parts:Set<number>;ref:Ref;national:boolean;original:Row}>();
 let reserving=true;
 function include(part:number,key:string){
    if(!/^[A-Za-z0-9_.-]+_short$/.test(key))return;
    if(reserving){register(part,key);return;}
    const stored=shortFields.get(key);
    if(stored){stored.parts.add(part);return;}
    const original:Row={};
    for(const language of ['zh','en'] as const){
       const entry=resolveText(key,language,true);
       original[language]=entry.value||entry.hit?.text||'';
    }
    shortFields.set(key,{parts:new Set([part]),ref:register(part,key),national:key.startsWith(tag+'_'),original});
 }
 function inspectKey(part:number,key:string){
    if(!key)return;
    for(const language of ['zh','en'] as const){
       const {chain}=resolveText(key,language,true);
       for(const k of chain)if(k.endsWith('_short'))include(part,k);
    }
 }
 function alternatives(part:number,key:string){
    if(!key||key.endsWith('_short'))return;
    for(const prefix of [tag+'_','']){
       const full=prefix+key;
       if(exists(full)||p.overrides[full])register(part,full);
       inspectKey(part,full);
       const short=full+'_short';
       if(translations.zh[short]||translations.en[short]||p.overrides[short])inspectKey(part,short);
    }
 }
 // Establish a single order across sibling roles before filtering to this screen.
 alternatives(1,base.technology);
 for(const r of rows){
    alternatives(r.equipment===r.base?3:4,r.equipment);
    alternatives(7,r.names.prefill||r.equipment);
    for(const uid of p.groups.get(r.equipment)||[]){
       const key=modelAt(r.equipment,uid).key;
       inspectKey(6,key);
       if(!key.endsWith('_short')&&(translations.zh[key+'_short']||translations.en[key+'_short']))inspectKey(6,key+'_short');
    }
 }
 reserving=false;
 alternatives(1,base.technology);
 alternatives(3,base.equipment);
 if(t.equipment!==base.equipment)alternatives(4,t.equipment);
 alternatives(7,t.names.prefill||t.equipment);
 refs.forEach((r,i)=>inspectKey(i,r.key));
 for(const uid of p.groups.get(t.equipment)||[])inspectKey(6,forModel(uid).key);
 for(const [i,r] of refs.entries()){
    if(!r.key||r.key.endsWith('_short'))continue;
    const short=r.key+'_short';
    if(translations.zh[short]||translations.en[short]||p.overrides[short])inspectKey(i,short);
 }
 for(const uid of p.groups.get(t.equipment)||[]){
    const k=forModel(uid).key+'_short';
    if(translations.zh[k]||translations.en[k]||p.overrides[k])inspectKey(6,k);
 }
 const shorts=[...shortFields.values()];
 const hostKeys=['',base.technology,base.technology+'_desc',hostKey(base.equipment),t.equipment,role(t),'',hostKey(t.names.prefill)];
 const nativeRefs=hostKeys.map(k=>({key:k,path:k?resolveText(k,lang,true).path:'',code:registry.get(k)?.code||''}));
 const info=(i:number,r=refs[i])=>[uiText(captions[i]),r.code,r.short,r.path,sourceNote(r.note),numberNote(r.code)].filter(Boolean).join(' · ');
 const shortText=(key?:string)=>{
    const r=key&&registry.get(key.trim());
    return r&&r.short?r.value:undefined;
 };
 return {registry,resolveText,refs,nativeRefs,shorts,shortText,visible,forModel,info,technology,description,production,type,position,model,prefill};
}
export type NameFields=ReturnType<typeof resolveNames>;
export function numberNote(code:string){
 const order=code.split('-')[1];
 return order?uiText('同一科技、同一用途下的第 {0} 个不同本地化键',order):'';
}
export function labelData(r:Ref,use:number|string){
 const caption=uiText(typeof use==='number'?captions[use]:use);
 const part=typeof use==='number'?use:use==='蓝图标题'?4:6;
 const compact=fieldText('Name'+part);
 const hint={'--field-caption':JSON.stringify(compact.slice(0,-('Name'+part).length)),
    '--field-id':JSON.stringify('Name'+part),'--field-use':JSON.stringify(caption+' · '),
    '--field-code':JSON.stringify([r.code,r.short].filter(Boolean).join(' · '))} as React.CSSProperties;
 return {style:hint,'data-name-compact':compact,'data-name-id':r.code||undefined,'data-name-key':r.key||undefined,
    'data-name-use':caption,'data-name-short':r.short,title:[caption,r.short,r.path,sourceNote(r.note),numberNote(r.code)].filter(Boolean).join(' · ')};
}

type MatrixProps={setLang:(lang:'zh'|'en')=>void;prefill:boolean;mode?:string;names:NameFields;tier:Tier;tag:string;lang:'zh'|'en';values:Row;write:(id:string,national:boolean,labels:Row)=>void;tech?:boolean};
export function NameMatrix({setLang,prefill,mode,names,tier:t,tag,lang,values,write,tech}:MatrixProps){
 const [chosen,select]=useState(prefill?t.names.prefill||'':'');
 const advanced=useAdvanced();
 const options=new Map<string,string>();
 if(tech){
    if(names.shorts.some(x=>x.parts.has(1)))options.set(t.technology,fieldText('Name1'));
 }else{
    options.set(t.equipment,fieldText('Name4'));
    if(t.names.prefill&&t.names.prefill!==t.equipment)options.set(t.names.prefill,fieldText('Name7'));
 }
 for(const x of names.shorts){
    if(tech?!x.parts.has(1):!x.parts.has(7)&&!x.parts.has(4)&&!x.parts.has(3)&&!x.parts.has(6))continue;
    const base=x.ref.key.slice(0,-6);
    const plain=base.startsWith(tag+'_')?base.slice(4):base;
    if(!options.has(plain))options.set(plain,uiText('关联名称 ·')+' '+plain);
 }
 const base=options.has(chosen)?chosen:options.keys().next().value;
 if(!base)return null;
 const input=(country:boolean,short:boolean)=>{
   const id=(country?tag+'_':'')+base+(short?'_short':'');
   const label=uiText((country?'国家':'通用')+(short?'短名':'全名'));
   const r=names.registry.get(id);
   const original=names.resolveText(id,lang,true);
   const effective=names.resolveText(id,lang);
   const fallback=country?names.resolveText(base+(short?'_short':'')).value:undefined;
   const locked=!short&&base===t.base&&/(chassis|airframe|ship_hull)/.test(t.role+' '+base);
   const placeholder=(!locked&&!country&&!short&&!mode&&base===t.equipment?t.defaults?.[lang]:'')||(values[id]?.[lang]?original:effective).value||(fallback?'沿用 '+fallback:'未设置');
   return <label title={[id,original.path!==id?original.path:'',country?tag:uiText('所有使用此键的国家')].filter(Boolean).join(' · ')}>
     <span>{label}{advanced&&r?.code?' · '+r.code:''}</span>
     <input disabled={locked} title={locked?uiText("请通过上方 Name4 名称来源编辑装备类型"):undefined} data-local-key={id} aria-label={label} value={values[id]?.[lang]||''} placeholder={placeholder}
       onChange={e=>write(id,country,{...values[id],[lang]:e.target.value})}/>
   </label>
 };
 return <div className="gi-names">
   <div className="gi-name-options">{options.size>1?<select aria-label={uiText("名称用途")} value={base} onChange={e=>select(e.target.value)}>
     {[...options].map(([id,name])=><option key={id} value={id}>{name}</option>)}
   </select>:<strong>{options.get(base)}</strong>}
   <select aria-label={uiText("名称语言")} value={lang} onChange={e=>setLang(e.target.value as 'zh'|'en')}>
     <option value="zh">{uiText("简体中文")}</option><option value="en">English</option>
   </select></div>
   <div>{input(true,false)}{input(false,false)}{input(true,true)}{input(false,true)}</div>
   <small>{tag} {uiText("· 通用键跨国家共享，留空恢复默认。")}{base===t.equipment&&(mode&&mode!=='原版'?'当前阶段另有名称设置，优先显示阶段名称。':!mode&&t.defaults?.[lang]?'通用全名默认取装备定位 [年份]。':'')}</small>
 </div>;
}
