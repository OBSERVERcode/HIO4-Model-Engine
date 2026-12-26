import {useAdvanced} from './DisplayMode';
import LoadingRing from './LoadingRing';
import SpecialProjectMark from './SpecialProjectMark';
import {useEffect,useId,useState} from 'react';
import {ChevronRight16Regular} from '@fluentui/react-icons';
import {Field,Text} from '@fluentui/react-components';
import {useProjectBridge,type State,type Row} from './api';
import {gamePositions,gamePositionName} from './gamePositions';
import {positionCatalogue} from './positionCatalog';
import {hostBadge,hostId,hostMarks,modelRoutes} from './hostCatalog';
import {t} from './i18n';
import CodeName from './CodeName';
import vanilla from '../shared/vanilla_positions.json';
import {extended} from './hostCatalog';
import kr from '../shared/kr_positions.json';
import utt from '../shared/utt_positions.json';

export function chain(state:State,row:Row):Row{
 const key=hostId(state.project);
 if(extended[key])return extended[key].positions[row.archetype]||(vanilla as Record<string,Row>)[row.archetype]||{tiers:[]};
 if(key==='kr')return (kr as Record<string,Row>)[row.archetype]||(vanilla as Record<string,Row>)[row.archetype]||{tiers:[]};
 const fromMod=key==='utt'?(utt as Record<string,Row>)[row.archetype]:undefined;
 const base=key==='vanilla'||key==='utt'?(vanilla as Record<string,Row>)[row.archetype]:undefined;
 return fromMod||base||{tiers:[]};
}
export function projectRecords(item:Row):Row[]{
 const related=(item.tiers||[]).filter((t:Row)=>t.project_tech).map((t:Row)=>({project:t.technology,equipment:t.equipment,file:t.tech_file,viaTech:true}));
 return [...(item.special||[]),...related];
}
const token=(tier:Row)=>tier.technology+'/'+tier.equipment;

export function PositionSummary({state,row}:{state:State;row:Row}){
 const marks=hostMarks(state,true);
 const major=positionCatalogue(state,'game').find(c=>c.code===row.major_class);
 const middle=major?.children.find((x:Row)=>x.key===row.subrange);
 return <section className="mapped-position-list position-summary">
  <strong>{t('游戏定位')} · {t('只读')}</strong>
  <CodeName level="I" badge={marks.get(row.major_class)} code={major?.code||row.major_class} name={major?.name||row.major_class}/>
  <CodeName level="II" badge={marks.get(row.major_class+"/"+row.subrange)} code={middle?.code||row.subrange} name={middle?.name||row.subrange}/>
  <CodeName level="III" code={row.code||row.archetype} name={gamePositionName(row)} badge={hostBadge(state.project,row)} trailing={<SpecialProjectMark category records={projectRecords(chain(state,row))}/>}/>
 </section>;
}

function TierDetails({tier,assignment}:{tier:Row;assignment?:Row}){
 const [open,setOpen]=useState(false);
 const id=useId();
 const entries:Row[]=assignment?.targets||[];
 const source=[tier.tech_file,tier.equipment_file].filter(Boolean).join(' → ');
 if(!entries.length&&!source)return null;
 return <div className="tier-details">
  <button type="button" className="tier-disclosure" aria-expanded={open} aria-controls={id} onClick={()=>setOpen(!open)}>
   <ChevronRight16Regular aria-hidden="true"/>
   {entries.length?t('默认模型与图标'):t('来源文件')}
   {entries.length>0&&<span className="tier-count">{entries.length}</span>}
   {assignment?.conflict&&<span className="tier-warning">{t('默认项冲突')}</span>}
  </button>
  <div id={id} hidden={!open}>
   {open&&<>
    {assignment?.conflict&&<div role="alert">{t('同一国家有多个默认模型，请核对')}</div>}
    {entries.map(entry=><div className="tier-default" key={entry.uid+entry.tag}>
      <div><b>{entry.tag}</b> · {entry.name}</div>
      <div>{t('生产图标')} · {entry.icon?<code title={entry.icon}>{entry.icon.split('/').pop()}</code>:t('沿用宿主')}</div>
      {entry.icon&&<code>{entry.gfx}</code>}
    </div>)}
    {source&&<code className="tier-source">{source}</code>}
   </>}
  </div>
 </div>;
}

export function TechnologyLinks({state,row,defaults={}}:{state:State;row:Row;defaults?:Record<string,Row>}){
 const item=chain(state,row);
 const tiers:Row[]=item.tiers||[],special:Row[]=item.special||[];
 return <section className="utt-link">
  <section className="mapped-position-list">
   <strong>{t('链路定义')}</strong>
   <div>archetype · <code>{row.archetype}</code></div>
   {item.family&&item.family!==row.archetype&&<div>{t('装备族')} · <code>{item.family}</code></div>}
   <div>sprite · <code>{row.sprite||item.sprite||'—'}</code></div>
   <div>{t('科技')} · {tiers.length===1?tiers[0].technology:tiers.length?t('{0} 个档位',tiers.length):'—'}</div>
   {item.pool&&<div>graphic_db · default · pool · {item.weight}<br/><code>{item.pool}</code></div>}
   {!tiers.length&&!special.length&&!item.pool&&<Text size={200}>{t('没有可核实的年份科技')}</Text>}
  </section>
  <div className="utt-tiers">{tiers.map(tier=><details key={token(tier)}>
    <summary>{tier.year} · {tier.equipment}<SpecialProjectMark records={tier.project_tech?[{project:tier.technology}]:undefined}/></summary>
    <div>{t('科技')} · {tier.technology}</div><div>{t('母型')} · {tier.base}</div>
    <div>parent · {tier.parent||'—'}</div>
    <div>{t('宿主原值')} · visual_level {tier.level||'—'}</div>
    <TierDetails tier={tier} assignment={defaults[tier.equipment]}/>
  </details>)}
  {special.map(p=><details key={p.project+p.equipment}><summary><SpecialProjectMark records={[p]}/>{t('特殊项目')} · {p.equipment}</summary>
   <div>{p.project}</div><code>{p.file}</code></details>)}</div>
 </section>;
}

export default function ModelTechnology({state,row,onChange}:{state:State;row:Row;onChange:(value:Row)=>void}){
 const bridge=useProjectBridge();
 const advanced=useAdvanced();
 const key=hostId(state.project),choices=row.tech_choices||{},picks=choices[key]||{};
 const family=state.families.find(f=>f.family_uid===row.family_uid);
 const roles=[row.reality_role??family?.reality_role,...(row.additional_roles||[])].filter(Boolean);
 const ids=[row.route_uid,...(row.route_uids||[])];
 const available=gamePositions(state);
 const links=row.registration_links?.[key];
 const routes=modelRoutes(state,row,roles[0],available)??available.filter(r=>roles.length?r.reality_roles.some((id:string)=>roles.includes(id))||
  (links?.role===roles[0]&&links?.extra?.includes(r.archetype)):ids.includes(r.route_uid));
 const year=row.first_service_year??family?.first_service_year;
 const [result,setResult]=useState<Row[]>(),[error,setError]=useState('');
 const payload=JSON.stringify({revision:state.project.revision,model:{
  family_uid:row.family_uid,is_base:row.is_base,model_uid:row.model_uid,first_service_year:year,recipient_tag:row._game_tag||row.recipient_tag,
  route_uids:routes.map(r=>r.route_uid),tech_choices:choices,reality_role:roles[0],
  registration_links:{[key]:row.registration_links?.[key]},
  original_registrations:row.original_registrations,registration_record:{定位:row.registration_record?.定位,具体装备:row.registration_record?.具体装备,UTT原装备:row.registration_record?.UTT原装备,UTT原科技:row.registration_record?.UTT原科技}}});
 useEffect(()=>{
  let stale=false;
  setResult(undefined);setError('');
  const timer=setTimeout(()=>bridge<Row[]>('model_tech_choices',JSON.parse(payload))
   .then(data=>{if(!stale)setResult(data)}).catch(e=>{if(!stale)setError(String(e))}),180);
  return ()=>{stale=true;clearTimeout(timer)};
 },[payload]);
 if(!routes.length)return null;
 return <section className="mapped-position-list model-technology">
  <strong>{t('科技年份')}</strong>
  {advanced&&row.registration_record?.UTT原装备&&key==='utt'&&<Text size={200}>UTT · {row.registration_record.UTT原年} · {row.registration_record.UTT原装备} · {row.registration_record.UTT原科技}</Text>}
  {routes.map(r=>{
   const name=r.archetype,item=chain(state,r),tiers:Row[]=item.tiers||[];
   const pick=result?.find(p=>p.archetype===name);
   const pin=picks[name]||'';
   const label=gamePositionName(r);
   if(!tiers.length)return <div key={name}>{label}<SpecialProjectMark records={item.special}/> · {item.special?.length?item.special.map((p:Row)=>t('特殊项目')+' · '+p.project+' → '+p.equipment).join(' / '):item.pool?t('通用池'):t('没有可核实的年份科技')}</div>;
   return <Field label={projectRecords(item).length?<span>{label}<SpecialProjectMark category records={projectRecords(item)}/></span>:label} key={name}>
    <select aria-label={label+' · '+t('科技年份')} data-tier={name} value={pin} onChange={e=>{
      const next={...picks};
      if(e.target.value)next[name]=e.target.value;else delete next[name];
      onChange({...choices,[key]:next});
    }}>
      <option value="">{t('自动匹配')}</option>
      {pin&&!tiers.some(x=>token(x)===pin)&&<option value={pin}>{t('档位失效')}</option>}
      {tiers.map(x=><option key={token(x)} value={token(x)}>{advanced||tiers.some(y=>x!==y&&x.year===y.year)?[x.year,x.equipment,x.technology].join(' · '):x.year}</option>)}
    </select>
    <Text size={200} data-tier-preview={name}>{pick?.registrations?.length?pick.registrations.map((s:Row)=>advanced?[s.year,s.equipment,s.technology].join(' · '):s.year).join(' / '):pick?.equipment?
     [pick.mode==='manual'?t('手动指定'):pick.mode==='family'?t('跟随基本款'):pick.mode==='host'?t('UTT 原档'):pick.mode==='service'?t('按服役年'):pick.mode==='fill'?t('补空档'):t('自动匹配'),pick.year,...(advanced?[pick.equipment,pick.technology]:[])].join(' · ')
     :pick?.mode==='early'?t('早于首个科技档，请核对'):pick?.mode==='invalid'?t('档位失效'):pick?.mode==='ambiguous'?t('同年多条链路，请手动选择'):!result&&!error?<LoadingRing/>:'—'}</Text>
   </Field>
  })}
  {error&&<Text role="alert">{error}</Text>}
 </section>;
}
