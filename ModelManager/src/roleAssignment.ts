import {clone,uid,type Row,type State} from './api';
import {hostId,modelRoutes} from './hostCatalog';
import {gamePositions} from './gamePositions';
import type {ModelView} from './modelPosition';

// Both the form and the drop board must respect explicit host bindings and disabled mappings.
export function realityPatch(state:State,row:Row,role:Row,routes:Row[],origin='manual'){
 const id=role.id;
 const matches=row.mapping_disabled?[]:modelRoutes(state,row,id,routes)??routes.filter(r=>(r.reality_roles||[r.reality_role]).includes(id));
 const mapped=matches.find(r=>r.route_uid===row.route_uid)||matches[0];
 return {role_origin:origin,additional_roles:(row.additional_roles||[]).filter((other:string)=>other!==id),
   reality_role:id,reality_major:role.major,reality_group:role.group,route_uids:matches.map(r=>r.route_uid),
   route_uid:mapped?.route_uid||'',routes_unlocked:!!row.mapping_disabled,host_unmapped:!mapped,
   major_class:role.major,subrange:role.subrange||role.group};
}

export function gamePatch(row:Row,route?:Row){
 const id=route?.route_uid||'';
 return {routes_unlocked:true,mapping_disabled:false,host_unmapped:!route,route_uid:id,route_uids:route?[id]:[],
   ...(!row.reality_role&&route?.major_class&&route?.subrange?{major_class:route.major_class,subrange:route.subrange}:{})};
}

export function gameLink(state:State,row:Row,patch:Row){
 return {...patch,model_route_links:{...row.model_route_links,[hostId(state.project)]:{route_uid:patch.route_uid}}};
}

export function moveToRole(state:State,id:string,view:ModelView,target:Row){
 const next=clone(state);
 const model=next.models.find(m=>m.model_uid===id&&!m.deleted)!;
 const family=next.families.find(f=>f.family_uid===model.family_uid)!;
 const row={...family,...model,reality_role:model.reality_role||family.reality_role};
 if(view==='game'){
   Object.assign(model,gameLink(state,row,gamePatch(row,target)));
 }else{
   Object.assign(model,realityPatch(state,row,target,gamePositions(state)));
   // A base is also the fallback role for all its variants. Detach before syncing the family.
   if(next.models.some(m=>!m.deleted&&m!==model&&m.family_uid===model.family_uid))model._splitFamily=uid();
 }
 return next;
}
