// Practical, extensible role catalog. These are real-world roles, not game keys.
import {uiLanguage} from './i18n';
import catalog from '../shared/reality_catalog.json';
export type RealityRole={id:string;name:string;en:string;major:string;branch:string;code:string;group:string;official_key:string;mapping_status:string;note:string;evidence:string;definition_kind:string};
export const realityRoles:RealityRole[]=catalog;

import type {State,Row} from './api';
export function realityRoleLabel(role: Row): string {
  return uiLanguage() === 'en' && role.en ? role.en : role.name;
}

export function realityRolesFor(state:State):Row[]{const base=new Map<string,Row>(realityRoles.map(r=>[r.id,r]));for(const r of state.project.reality_snapshot||[])base.set(r.id,{...base.get(r.id),...r});for(const r of state.project.reality_catalog||[])base.set(r.id,r);return [...base.values()].map(r=>({...r,...(state.project.reality_position_overrides?.[r.id]||{})})).map(r=>({...r,branch:state.project.major_branches?.[r.major]||r.branch})).filter(r=>r.name?.trim()&&!state.project.deleted_reality_ids?.includes(r.id));}
