import type {State,Row} from './api';
import {realityRoleLabel,realityRolesFor} from './realityRoles';
import {positionCatalogue} from './positionCatalog';
// Display placement follows current positioning, independently of numbering fields.
export type ModelView='reality'|'game';

// View rows are transient. Editors and counts always use the underlying model UID.
export function viewRows(model:Row,view:ModelView):Row[]{
 // A game comparison annotates the same model. Never fan out a row per route.
 return view==='game'?[{...model,viewRoute:model.route_uid}]:[model];
}
export function modelPositionResolver(state:State,view:ModelView='reality'){
 const roles=new Map(realityRolesFor(state).map(r=>[r.id,r]));
 const categories=positionCatalogue(state,'reality');
 return (family:Row|undefined,model?:Row)=>{
  const role=roles.get(model?.reality_role||family?.reality_role);
  const useReality=!!role;
  const major=useReality?role.major:'X';
  const sub=useReality?role.subrange||role.group:'pending';
  const mid=categories.find(c=>c.code===major)?.children.find((m:Row)=>m.key===role?.group||m.sourceKey===sub);
  return {major_class:major,subrange:useReality?role.group||sub:sub,middleLabel:useReality?`${mid?.code||role.code} ${role.group}`:`${mid?.code||''} ${mid?.name||sub}`,label:useReality?`${role.code} ${realityRoleLabel(role)}`:undefined};
 };
}
