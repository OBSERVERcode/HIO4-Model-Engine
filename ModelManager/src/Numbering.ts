import defaults from '../shared/number_ranges.json';
import type {Row,State} from './api';
export type Interval={key:string;capacity:number};
export function intervals(state:State,major:string):Interval[]{
 const configured=state.project.numbering_plan?.[major];if(configured)return configured.map((r:Interval)=>({...r}));
 return Object.entries((defaults as Record<string,Record<string,number[]>>)[major]||{}).map(([key,[a,b]])=>({key,capacity:(b-a+1)/10}));
}
export function withIntervals(state:State,major:string,keys:string[]):Interval[]{const rows=intervals(state,major);for(const key of keys)if(!rows.some(r=>r.key===key))rows.push({key,capacity:0});return rows;}
export function capacityUsed(state:State,major:string,key:string){const countries:Record<string,number>={};for(const f of state.families)if(f.major_class===major&&f.subrange===key&&f.numbering_member!==false)countries[f.country_uid]=(countries[f.country_uid]||0)+1;return Math.max(0,...Object.values(countries));}
export function sortMiddles(children:Row[],project:Row,major:string,mode='game'):Row[]{const order:string[]=mode==='game'?(project.numbering_plan?.[major]||[]).map((r:Interval)=>r.key):project.reality_middle_order?.[major]||[];const rank=(key:string)=>{const i=order.indexOf(key);return i<0?order.length:i;};return [...children].sort((a,b)=>rank(a.key)-rank(b.key));}
