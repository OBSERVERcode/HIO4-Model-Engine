import {intervals} from './Numbering';
import { type State, type Row, uid } from './api';
import {middleFor} from './catalog';
export const slug = (name:string) => name.replace(/[^A-Za-z0-9_]+/g,'_').replace(/^_+|_+$/g,'').replace(/^(?=\d)/,'M_') || 'Model_'+uid().slice(0,8);
export function authorFamily(state:State, row:Row, fresh:boolean) {
 const routes: string[] = [...new Set<string>((row.route_uids || (row.route_uid ? [row.route_uid] : [])).filter(Boolean))];
 // One family/model identity; alternative routes are bindings, never cloned families.
 const targets = routes.length ? [routes[0]] : [''];
 targets.forEach((routeId,index)=>{
   const route=state.routes.find(r=>r.route_uid===routeId);
   let family=state.families.find(f=> index===0 ? f.family_uid===row.family_uid : f.origin_family_uid===row.family_uid&&f.route_uid===routeId);
   const created=!family;
   const preserveNumbering=family&&(!!row.reality_role||family.route_uid===routeId||(!family.route_uid&&state.models.some(m=>m.family_uid===family!.family_uid&&m.route_uid===routeId)));
   const numbering=family&&{major_class:family.major_class,subrange:family.subrange};
   if(!family){family={family_uid:index===0?row.family_uid:uid()};state.families.push(family);}
   Object.assign(family,row,{family_uid:family.family_uid,route_uid:routeId,origin_family_uid:row.family_uid});
   if(!row.reality_role && route?.major_class && route?.subrange)Object.assign(family,{major_class:route.major_class,subrange:route.subrange});
   if(preserveNumbering&&numbering)Object.assign(family,numbering);
   // An empty draft must not consume a number in the current toolbar category.
   const pending=created&&!routeId&&!row.reality_role&&state.project.export_mode==='plugin';
   if(pending)Object.assign(family,{major_class:'X',subrange:'pending',awaiting_position:true});
   const canNumber=!pending&&intervals(state,family.major_class).some(r=>r.key===family!.subrange&&r.capacity>0);
   if(!canNumber)family.numbering_member=false;
   // A new group inherits the group's existing ordering policy, never mixes modes.
   family.sort_mode=state.families.find(f=>f!==family&&f.country_uid===family!.country_uid&&f.major_class===family!.major_class&&f.subrange===family!.subrange)?.sort_mode || 'auto';
   if(created){
     state.models.push({model_uid:uid(),family_uid:family.family_uid,is_base:true,numbering_member:canNumber,enabled:false,
       name_en:row.name_en,name_zh:row.name_zh,reality_role:row.reality_role,reality_major:row.reality_major,reality_group:row.reality_group,author:row.author || '',symbol_slug:slug(row.name_en),route_uid:routeId});
   }
   state.models.filter(m=>m.family_uid===family!.family_uid).forEach(m=>{
     if(m.is_base){
       for(const field of ['reality_role','reality_major','reality_group','mapping_disabled','model_route_links','additional_roles']){
         if(field in row)m[field]=row[field];
       }
       m.author=row.author || m.author || '';
       m.series_name=row.series_name?.trim()||'';
       m.manual_series=!!m.series_name;
       if(row.series_family_label!==undefined)m.series_family_label=row.series_family_label.trim();
     }
     if(m.is_base || m.variant_suffix!==undefined){m.name_en=[row.name_en,m.is_base?'':m.variant_suffix].filter(Boolean).join(' ');m.name_zh=[row.name_zh||row.name_en,m.is_base?'':m.variant_suffix].filter(Boolean).join(' ');}
     if(routeId)m.route_uid=routeId;
     if(routes.length){
       m.route_uids=routes;
     }
   });
 });
}
