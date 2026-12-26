import links from '../shared/game_role_links.json';
export const gameReferences:Record<string,Row>=links;
const commonLinks=Object.fromEntries(Object.entries(gameReferences).filter(([,r])=>r.default).map(([id,r])=>[id,[r.default]]));
import extra from '../shared/extended_hosts.json';
import kr from '../shared/kr_positions.json';
import base from '../shared/host_profiles.json';
import type {Row,State} from './api';

export const extended:Record<string,Row>=extra;
export const hostName=(id:string)=>extended[id]?.badge||(id==='kr'?'KR':id==='utt'?'UTT':'');
const additions=Object.fromEntries(Object.entries(extended).map(([id,data])=>[id,{...base.vanilla,
 label:data.badge,badge:data.badge,routes:data.routes,changed_positions:Object.keys(data.positions)}]));
const definitions={...base,...additions,kr:{...base.vanilla,label:'Kaiserreich (KR)',badge:'KR',changed_positions:Object.keys(kr)}};
export const hostProfiles=Object.entries(definitions).map(([id,item])=>({id,label:item.label,shield:item.shield}));
export const hostId=(project?:Row):string=>project?.model_import?.host_kind||'vanilla';
export const profileFor=(project?:Row):Row=>(definitions as Record<string,Row>)[hostId(project)]||{};
const hosts=Object.entries(definitions) as [string,Row][];
const exclusive=new Set<string>(hosts.flatMap(([,p])=>p.routes.map((r:Row)=>r.archetype)));
const tierAliases=new Set(hosts.flatMap(([,p])=>Object.keys(p.tier_aliases||{})));
export function hostBadge(project:Row,r:Row):string|undefined{
 const p=profileFor(project);
 return p.badge&&(p.routes.some((x:Row)=>x.archetype===r.archetype)||p.changed_positions?.includes(r.archetype))?p.badge:undefined;
}
export function availableOnHost(project:Row,r:Row){
 if(r.definition_verified)return true;
 return !tierAliases.has(r.archetype)&&(!exclusive.has(r.archetype)||!!profileFor(project).routes?.some((x:Row)=>x.archetype===r.archetype));
}

// Mirror hio4_host_profiles.effective_routes without rewriting the saved base routes.
export function hostRoutes(state:State):Row[]{
 const {project}=state;
 const defaults:Record<string,string[]>={...commonLinks,...profileFor(project).links};
 const custom:Record<string,string[]>=project.role_links?.[hostId(project)]||{};
 const claimed=new Set<string>(),assigned=new Set<string>();
 return state.routes.filter(r=>availableOnHost(project,r)).map(r=>{
  const roles=new Set<string>((r.reality_roles||[r.reality_role]).filter((id:string)=>id&&!(id in defaults)&&!(id in custom)));
  if(!claimed.has(r.archetype)&&(r.official_catalog_key||exclusive.has(r.archetype)||r.definition_verified)){
   for(const [role,families] of Object.entries(defaults))if(!(role in custom)&&families.includes(r.archetype))roles.add(role);
   claimed.add(r.archetype);
  }
  for(const [role,ids] of Object.entries(custom))if(ids[0]===r.route_uid)roles.add(role);
  const active=[...roles].filter(id=>!assigned.has(id));
  active.forEach(id=>assigned.add(id));
  return {...r,reality_roles:active};
 });
}

// Undefined uses ordinary role mappings. An empty list is an unresolved override.
export function modelRoutes(state:State,row:Row,role:string,available:Row[]){
 const model=row.model_uid?row:state.models.find(m=>m.family_uid===row.family_uid&&m.is_base&&!m.deleted);
 const link=(row.model_route_links??model?.model_route_links)?.[hostId(state.project)];
 if(link&&'route_uid' in link)return available.filter(r=>r.route_uid===link.route_uid);
 if(!role||!link||link.role!==role||model?.additional_roles?.length)return undefined;
 const matches=hostRoutes(state).filter(r=>r.archetype===link.archetype);
 return matches.length===1?available.filter(r=>r.route_uid===matches[0].route_uid):[];
}

export function hostMarks(state:State,game:boolean,activeRoutes?:Row[]){
 const marks=new Map<string,string>();
 if(game)for(const route of activeRoutes??hostRoutes(state)){
  const badge=hostBadge(state.project,route);
  if(!badge)continue;
  marks.set(route.major_class,badge);
  marks.set(route.major_class+'/'+route.subrange,badge);
  marks.set(route.route_uid,badge);
 }
 return marks;
}
