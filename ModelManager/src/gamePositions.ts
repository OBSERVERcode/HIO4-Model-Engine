import {extended,hostId,hostRoutes} from './hostCatalog';
import catalog from '../shared/utt_positions.json';
import type {Row,State} from './api';
import {t} from './i18n';
import registry from '../shared/official_registry.json';
const definitions=new Map<string,Row>(registry.map(r=>[r.name,r]));
export function gamePositions(state:State):Row[]{
 const seen=new Set<string>();
 return hostRoutes(state).flatMap(r=>{
  if(!r.name?.trim())return [];
  const target=hostId(state.project);
  const extra=extended[target]?.positions[r.archetype];
  if(extra&&(r.official_catalog_key||extended[target].routes.some((x:Row)=>x.route_uid===r.route_uid))){
    const id=target+':'+r.archetype;
    if(seen.has(id))return [];
    seen.add(id);
    return [{...r,sprite:extra.sprite}] as Row[];
  }
  const meta=state.project.model_import?.host_kind==='utt'?(catalog as Record<string,Row>)[r.archetype]:undefined;
  if(meta){
    const key='utt:'+r.archetype;
    if(seen.has(key))return [];
    seen.add(key);
    return [{...r,utt:true,sprite:meta.sprite,definition_verified:true} as Row];
  }
  if(r.adapter==='ui_fixture_only'||(!r.official_catalog_key&&!r.definition_verified))return [];
  const official=!!r.official_catalog_key,definition=definitions.get(r.archetype);
  if(official&&(!definition||definition.definition_kind==='equipment'))return [];
  const key=official?`official:${r.archetype}`:`route:${r.route_uid}`;
  if(seen.has(key))return [];seen.add(key);
  return [{...r,...(official?{name:definition!.label}: {})}];
 });
}

export function gamePositionName(r:Row):string{return r.utt?t(r.name):r.official_catalog_key?t(definitions.get(r.archetype)?.label||r.name):t(r.name||r.role||'');}
