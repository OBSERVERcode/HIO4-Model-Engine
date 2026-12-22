import {useState} from 'react';
import type {Row,State} from './api';
import {hostId} from './hostCatalog';
import {t} from './i18n';

export default function RegistrationDetails({row,state}:{row:Row;state:State}){
 const [tag,setTag]=useState('');
 const inv=row.source_inventory,group=inv?.registration_group;
 if(!group)return null;
 const host=hostId(state.project);
 const link=row.registration_links?.[host];
 const users:string[]=group.users;
 const countries=[group.country,...users.filter(v=>v!==group.country)];
 const selected=countries.includes(tag)?tag:group.country;
 const active=group.role===row.reality_role&&row.is_base!==false&&!row.source_mesh_override&&!Object.keys(row.original_choices||{}).length;
 const targets=active?link?.targets?.[selected]:undefined;
 const pins=Object.entries(targets||{}).flatMap(([role,values])=>(values as string[]).map(pin=>({role,pin})));
 const sites:Row[]=group.sites.map((s:Row,site:number)=>({...s,site})).filter((s:Row)=>s.tag===selected);
 const decisions=new Map<number,Row>((active?link?.resolutions||[]:[]).map((d:Row)=>[d.site,d]));
 const reasons:Record<string,string>={family:t('装备族登记'),chassis:t('同代底盘'),source_key:t('原实体装备键'),
  source_year:t('来源科技年份换算'),level_only:t('仅外观等级相同'),source_only:t('宿主无对应档位'),unmatched:t('原档位未匹配')};
 const records=new Map<string,Row>([inv,...(inv.aliases||[])].map(r=>[r.entity,r]));
 const manual=row.tech_choices?.[host]||{};
 return <details style={{overflowWrap:'anywhere'}} data-registration-group>
  <summary>{t('共享与原装备档位')} · {t('其他使用国家')} {countries.length-1} · {t('登记数')} {group.sites.length}</summary>
  <div>{t('来源国家')} · {group.country} · <code>{group.anchor}</code></div>
  <label>{t('查看原登记')} <select value={selected} onChange={e=>setTag(e.target.value)}>
   {countries.map(c=><option key={c} value={c}>{c} · {state.countries.find(r=>r.source_tag===c)?.name_zh||''}</option>)}
  </select></label>
  <div>{host} · {t('可匹配档位')} {pins.length}</div>
  {active&&link?.scoped?.[selected]?.length>0&&<div>{t('游戏定位')} · <code>{link.scoped[selected].join(' / ')}</code></div>}
  {pins.map(({role,pin})=><div key={role+pin}><code>{role} → {pin}</code>{manual[role]?' · '+t('手动指定'):''}</div>)}
  <small>{t('手动指定档位优先。取消指定后恢复该国原档位。')}</small>
  {sites.map((s,i)=>{
   const r=records.get(s.entity);
   const e=r?.memberships?.[s.index]||r?.classification?.sprite_link;
   const matched=pins.some(p=>p.pin.endsWith('/'+s.equipment));
   return <div key={i}><code>{s.entity}</code> · {s.equipment||s.sprite||e?.sprite}
    {decisions.has(s.site)?<small> · {reasons[decisions.get(s.site)!.reason]} <code>{decisions.get(s.site)!.pin||decisions.get(s.site)!.role}</code></small>
     :s.equipment&&!matched&&<small> · {t('原档位未匹配')}</small>}
    <div><small>{e?.file||r?.source?.file} ({e?.line||r?.source?.line})</small></div></div>;
  })}
 </details>;
}
