// Live preview of unsaved defaults. Checked against kernel/auto_weights.py by test_auto_weights.py.
type Model={family_uid?:string;first_service_year?:number;preferred_default?:boolean;is_base?:boolean};
export function autoWeights(ids:string[],models:Map<string,Model>,fallback:number,pinned?:string){
 const year=(u:string)=>Number(models.get(u)?.first_service_year||fallback);
 const decade=(u:string)=>Math.floor(year(u)/10)*10;
 const preferred=(u:string)=>Number(!!models.get(u)?.preferred_default);
 const base=(u:string)=>Number(!!models.get(u)?.is_base);
 const order=(a:string,b:string)=>decade(b)-decade(a)||preferred(b)-preferred(a)||base(b)-base(a)||
    year(b)-year(a)||(a<b?-1:a>b?1:0);
 const ranked=ids.slice().sort(order);
 const main=pinned&&ids.includes(pinned)?pinned:ranked.find(preferred)||ranked[0];
 const groups=new Map<number,Map<string,string[]>>();
 const weights=new Map<string,string>();
 if(!main)return {weights,overflow:0};
 for(const u of [main,...ranked.filter(u=>u!==main)]){
   const d=decade(u===main?ranked[0]:u);
   const family=models.get(u)?.family_uid||u;
   if(!groups.has(d))groups.set(d,new Map());
   const families=groups.get(d)!;
   if(!families.has(family))families.set(family,[]);
   families.get(family)!.push(u);
 }
 for(const [d,families] of groups){
   const rows=[...families.values()];
   if(rows.reduce((n,g)=>n+g.length,0)>100)return {weights:new Map<string,string>(),overflow:d};
   const dense=rows.length>10||rows.some(g=>g.length>10);
   let offset=0;
   rows.forEach((group,index)=>{
     if(!dense)offset=index*10;
     group.sort((a,b)=>Number(b===main)-Number(a===main)||base(b)-base(a)||order(a,b));
     for(const u of group)weights.set(u,d+'.'+String(99-offset++).padStart(2,'0'));
   });
 }
 return {weights,overflow:0};
}
