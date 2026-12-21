import {variantNames} from './variantNames';
import {clone,type State,type Row} from './api';
export function batchIcon(m:Row){
 const inv=m.source_inventory;
 return m.manual_icon??(inv?.plugin_card||inv?.relation)?.icon_path??'';
}
export function batchIcons(m:Row):string[]{
 const icon=batchIcon(m);
 if('manual_icon' in m||!m.original_choices)return icon?[icon]:[];
 const paths=(m.source_inventory?.original_routes||[]).filter((r:Row)=>{
   const mode=m.original_choices[r.index];
   return (mode==='managed'||mode==='native')&&r[mode]&&r.dds;
 }).map((r:Row)=>r.dds);
 return icon?[icon,...paths]:paths;
}
// The global filter is an index. Each pending row stays under its source country.
export function pendingByCountry(rows:Row[],families:Map<string,Row>,countries:Map<string,Row>){
 const groups=new Map<string,Row[]>();
 for(const model of rows){
  const family=families.get(model.family_uid)||model.pending_family;
  const tag=countries.get(family?.country_uid)?.source_tag||'GEN';
  if(!groups.has(tag))groups.set(tag,[]);
  groups.get(tag)!.push(model);
 }
 return [...groups].sort(([a],[b])=>Number(a==='GEN')-Number(b==='GEN')||a.localeCompare(b));
}
export function unclassified(m:Row){
 return !m.reality_role;
}
export function unmapped(m:Row){return !unclassified(m)&&!m.route_uid;}
export function preparationFamilies(state:State,main:State):Row[]{
 const bases=new Map<string,Row>();
 for (const m of main.models) if (!m.deleted&&m.is_base&&!bases.has(m.family_uid)) bases.set(m.family_uid,m);
 const families=main.families.filter(f=>!f.deleted).map(f=>{const b=bases.get(f.family_uid);return {...f,...(b?{name_en:b.name_en,name_zh:b.name_zh}:{}),_origin:'main'};});
 for(const m of state.models.filter(m=>!m.deleted&&!m.target_family_uid&&m.family_mode!=='existing')){
  const f=m.pending_family;if(!f)continue;
  families.push({...f,name_en:m.name_en,name_zh:m.name_zh,reality_role:m.reality_role,route_uid:m.route_uid,route_uids:m.route_uids,major_class:m.major_class||f.major_class,subrange:m.subrange||f.subrange,_origin:'pending',_base_uid:m.model_uid});
 }
 return families;
}
export function preparationView(state:State,main:State):State {
 const view=clone(state);const families=preparationFamilies(state,main);
 const byFamily=new Map(families.map(f=>[f.family_uid,f]));
 const pendingByUid=new Map(state.models.map(m=>[m.model_uid,m]));
 const mainBases=new Map<string,Row>();
 for (const m of main.models) if (!m.deleted&&m.is_base&&!mainBases.has(m.family_uid)) mainBases.set(m.family_uid,m);
 const used=new Set(state.models.filter(m=>!m.deleted&&m.target_family_uid).map(m=>m.target_family_uid));
 view.families=families.filter(f=>!state.project.preparation_hidden_families?.includes(f.family_uid)&&(f._origin==='main'?used.has(f.family_uid):!!f.reality_role));
 for(const m of view.models){
  const f=byFamily.get(m.target_family_uid||m.pending_family?.family_uid);
  if(!f||m.family_mode==='existing'&&!m.target_family_uid){m.family_uid='';continue;}
  m.family_uid=f.family_uid;
  if(m.target_family_uid){Object.assign(m,variantNames(m,f));const base=mainBases.get(f.family_uid)||pendingByUid.get(f._base_uid);Object.assign(m,{route_uid:base?.route_uid||f.route_uid,reality_role:base?.reality_role||f.reality_role,route_uids:base?.route_uids||f.route_uids});}
 }
 return view;
}
