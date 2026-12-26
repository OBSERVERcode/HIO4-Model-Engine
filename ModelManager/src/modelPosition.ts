import type {State,Row} from './api';
import {realityRoleLabel,realityRolesFor} from './realityRoles';
import {positionCatalogue} from './positionCatalog';
import {gamePositions,gamePositionName} from './gamePositions';
import {hostId,hostMarks} from './hostCatalog';

export type ModelView='reality'|'game';

// Index the active dependency's catalogue once. A model occupies one primary
// position even if registration supplied several secondary equipment bindings.
export function modelPositionResolver(state:State,view:ModelView='reality'){
 const host=hostId(state.project);
 const routes=gamePositions(state);
 const byId=new Map(routes.map(r=>[r.route_uid,r]));
 const byRole=new Map<string,Row>();
 for(const route of routes)for(const id of route.reality_roles)byRole.set(id,route);
 const roles=new Map(realityRolesFor(state).map(r=>[r.id,r]));
 const categories=positionCatalogue(state,view,false,routes);
 const middle=new Map<string,Row>();
 for(const c of categories)for(const m of c.children)middle.set(c.code+'/'+m.key,m);
 function primary(row:Row,role:string){
  if(row.mapping_disabled)return;
  const pin=row.model_route_links?.[host];
  if(pin&&'route_uid' in pin)return byId.get(pin.route_uid);
  const saved=byId.get(row.route_uid);
  // Explicit host exceptions and secondary roles are resolved by sync_bindings.
  if(!role||row.additional_roles?.length||pin?.role===role)return saved;
  return byRole.get(role);
 }
 const resolve=(family:Row|undefined,model?:Row)=>{
  const row=model||family||{};
  const id=row.reality_role||family?.reality_role;
  const role=roles.get(id);
  const route=primary(row,id);
  const unmapped=!!id&&!route;
  const unclassified=view==='game'?!route&&!id:!role;
  if(view==='game'&&!route)return {
   major_class:unmapped?'unmapped':'X',subrange:'pending',
   middleLabel:unmapped?'当前宿主未映射':'未分类',label:'待指定定位',unmapped,unclassified,route
  };
  const major=view==='game'?route?.major_class||'X':role?.major||'X';
  const sub=view==='game'?route?.subrange||'pending':role?.group||role?.subrange||'pending';
  const mid=middle.get(major+'/'+sub);
  const label=view==='game'&&route?[route.code||route.archetype,gamePositionName(route)].filter(Boolean).join(' '):
   role?[role.code,realityRoleLabel(role)].filter(Boolean).join(' '):'待指定定位';
  return {major_class:major,subrange:sub,middleLabel:[mid?.code,mid?.name||sub].filter(Boolean).join(' '),label,unmapped,unclassified,route};
 };
 return Object.assign(resolve,{categories,marks:hostMarks(state,view==='game',routes)});
}
