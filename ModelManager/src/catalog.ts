import {sortMiddles} from './Numbering';
import {orderCategories} from './classificationOrder';
import {profileFor} from './hostCatalog';
import standard from '../shared/position_categories.json';
import {majors,middle} from './classification';
import type {Row} from './api';
export function catalogue(project?:Row):Row[]{
 const series:Row[]=profileFor(project).series||[];
 const defaults=standard.map(group=>({...group,children:[...group.children,
  ...series.filter(x=>x.major===group.code&&!group.children.some(m=>m.key===x.key))
   .map(({key,code,name})=>({key,code,name}))]}));
 const gameExtra:Row[]=project?.classification_catalog||[];
 const extra:Row[]=[...gameExtra,...(project?.reality_classification_catalog||[]).filter((r:Row)=>!defaults.some(c=>c.code===r.code)&&!gameExtra.some(c=>c.code===r.code)).map((r:Row)=>({...r,children:[]}))];
 return orderCategories(defaults.map(d=>({...d,children:[...d.children.map(m=>({...m,...extra.filter(x=>x.code===d.code).flatMap(x=>x.children||[]).find((x:Row)=>x.key===m.key)})),...extra.filter(x=>x.code===d.code).flatMap(x=>x.children||[]).filter((m:Row)=>!d.children.some(c=>c.key===m.key))]})).concat(extra.filter(x=>!majors[x.code]) as any).map(c=>({...c,name:majors[c.code]|| (project?.major_labels?.[c.code]==='固定翼飞机'?'飞机':project?.major_labels?.[c.code]||c.name),children:sortMiddles(c.children.filter((m:Row)=>!project?.deleted_middle_keys?.includes('game/'+c.code+'/'+m.key)),project||{},c.code)})),project);
}
export function majorsFor(project?:Row):Record<string,string>{return Object.fromEntries(catalogue(project).map(c=>[c.code,c.name]));}
export function middleFor(project?:Row):Record<string,[string,string,string][]> {return Object.fromEntries(catalogue(project).map(c=>[c.code,(c.children||[]).map((m:Row)=>[m.key,m.code,m.name])]));}
