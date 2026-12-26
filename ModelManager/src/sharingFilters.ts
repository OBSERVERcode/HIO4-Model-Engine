import {t} from './i18n';
import type {Row} from './api';
export const scopes:Record<string,string>={
 countries:'指定国家或国家组',default:'全球 · default',europe:'欧洲',asia:'亚洲',africa:'非洲',
 north_america:'北美洲',south_america:'南美洲',australia:'大洋洲',middle_east:'中东'
};

export const filters={ideologies:'意识形态',continents:'大洲',groups:'国家组',cultures:'图形文化',sub_units:'子单位',dlcs:'DLC 与限制',exclude:'排除',countries:'国家'};
export type Axis=keyof typeof filters;
export const fields=Object.keys(filters) as Axis[];
export const labels:Record<string,string>={nationalism:'民族主义',democratic:'民主主义',neutrality:'中立',fascism:'法西斯主义',communism:'共产主义',western_european_gfx:'西欧',eastern_european_gfx:'东欧',asian_gfx:'亚洲',commonwealth_gfx:'英联邦',southamerican_gfx:'南美',african_gfx:'非洲',middle_eastern_gfx:'中东',modern_armor:'现代坦克',medium_armor:'中型坦克',light_armor:'轻型坦克',heavy_armor:'重型坦克',destroyer:'驱逐舰',modern_sp_artillery_brigade:'现代自行火炮',wheel_tank:'轮式坦克'};
export const split=(value='')=>value.split(/[\s,，、]+/).filter(Boolean);
export const byIdeology=(rule:Row)=>rule.scope==='default'&&split(rule.ideologies).length>0;
export const ideologyLabel=(values:string[])=>t('按意识形态')+' · '+values.map(v=>t(labels[v]||v)).join(' / ');
export function filterName(key:string,groups:Row={}){
 const [,axis,item]=key.split('/');
 return [t(filters[axis as Axis]),axis==='groups'?(groups[item]?.name||item):t(axis==='continents'?scopes[item]:labels[item]||item)].filter(Boolean).join(' · ');
}

// Index saved conditions, never expand dynamic criteria to a guessed list of nations.
export function usageIndex(models:Row[],users:Map<string,Row[]>){
 const index=new Map<string,Set<string>>();
 const mark=(k:string,id:string)=>{
    if(!index.has(k))index.set(k,new Set());
    index.get(k)!.add(id);
 };
 for(const m of models){
   if(m.deleted)continue;
   const id=m.model_uid,uses=users.get(id)||[];
   if(uses.length)mark('all',id);
   const add=(axis:Axis,v:string)=>{
     mark('share/'+axis,id);
     mark('share/'+axis+'/'+v,id);
   };
   for(const r of [...(m.cross_rules||[]),...uses.map(d=>d.cross)]){
      if(!r||r.enabled===false)continue;
      mark('all',id);
      if(r.scope&&r.scope!=='countries'&&!byIdeology(r))add('continents',r.scope);
      for(const k of ['groups','ideologies','cultures','sub_units','exclude'] as const)
         for(const v of split(r[k]))add(k,v);
      if(r.limit?.trim()){
         const remaining=r.limit.replace(/^\s*has_dlc\s*=\s*"([^"\n]+)"\s*$/gm,(_:string,v:string)=>{add('dlcs',v);return ''});
         if(remaining.trim())add('dlcs','原生条件');
      }
   }
 }
 return index;
}
