import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {buildSync} from 'esbuild';
import {createRequire} from 'node:module';
import {mkdtempSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

// Compare the actual TypeScript catalogue and model placement against the Python
// binding result. Reuse the same roles while switching project dependencies.
const temp=mkdtempSync(join(tmpdir(),'manager-positions-'));
try{
 const entry=join(temp,'positions.cjs');
 buildSync({entryPoints:['src/modelPosition.ts'],bundle:true,platform:'node',outfile:entry});
 const {modelPositionResolver}=createRequire(import.meta.url)(entry);
 const flagEntry=join(temp,'flagYears.cjs');
 buildSync({entryPoints:['src/flagYears.ts'],bundle:true,platform:'node',outfile:flagEntry});
 const {eraFlag,eraCountry,groupFlagYear,modelFlagYear}=createRequire(import.meta.url)(flagEntry);
 assert.equal(eraCountry('SOV',1990),undefined);
 assert.equal(eraCountry('SOV',1991).short_en,'Russia');
 assert.equal(eraCountry('SOV',1916).zh,'俄罗斯帝国');
 assert.equal(eraCountry('RUS',2024),undefined);
 assert.equal(eraCountry('GER','1949').short_zh,'德国');
 assert.equal(eraCountry('ITA',1946).zh,'意大利共和国');
 assert.equal(eraCountry('HUN',1990).en,'Republic of Hungary');
 assert.equal(eraCountry('HUN',null),undefined);
 for(const [tag,start,end,code] of [
   ['GER',1871,1918,'imperial'],['GER',1919,1932,'de'],['GER',1933,1934,'imperial'],
   ['GER',1935,1945,undefined],['GER',1949,2026,'de'],['PRC',1936,1948,undefined],
   ['PRC',1949,2026,'cn'],['CHI',1912,1927,'fiveColours'],['CHI',1928,2026,undefined],
   ['SOV',1896,1917,'ru'],['SOV',1922,1990,undefined],['SOV',1991,2026,'ru'],
   ['USA',1960,2026,'us'],['ITA',1946,2026,'it'],['HUN',1957,2026,'hu']]){
   for(const y of [start,String(end)])assert.equal(eraFlag(tag,y),code,tag+' '+y);
 }
 for(const value of [null,'',false,1949.2,'1991.1.1',NaN,0,2500])assert.equal(eraFlag('GER',value),undefined);
 for(const tag of ['RUS','GEN','all','MAN','DDR','ZZZ'])assert.equal(eraFlag(tag,2020),undefined);
 const family={first_service_year:1990},years=new Map([['a',family]]);
 const old={model_uid:'1',family_uid:'a'},modern={...old,model_uid:'2',first_service_year:1992};
 assert.equal(modelFlagYear(modern,family),1992);
 assert.equal(modelFlagYear({pending_family:family}),1990);
 const rows=[old,modern,{...modern,deleted:true,first_service_year:2000}];
 assert.equal(groupFlagYear(rows,null,years),1992);
 assert.equal(groupFlagYear(rows,'1',years),1990);
 console.log('PASS country flag timeline, model and family year, selection, fallback');
 const samples=JSON.parse(execFileSync('python',['-B','-X','utf8','-c',`
import sys,json
sys.path.insert(0,'kernel')
from hio4_core import empty_project
from hio4_bindings import sync_bindings
from hio4_host_profiles import PROFILES,ROLES
s=empty_project('position test')
s['models']=[dict(model_uid=k,reality_role=k) for k in ROLES]
data=[]
for host in PROFILES:
    s['project']['model_import']={'host_kind':host}
    sync_bindings(s)
    data.append(json.dumps({k:s[k] for k in ('project','routes','models')},ensure_ascii=False))
print('['+','.join(data)+']')
`],{encoding:'utf8',maxBuffer:32*1024*1024}));
 for(const state of samples){
  const host=state.project.model_import.host_kind;
  const game=modelPositionResolver(state,'game'),real=modelPositionResolver(state,'reality');
  const targets=new Set();
  for(const model of state.models){
   const route=state.routes.find(r=>r.route_uid===model.route_uid);
   const p=game(undefined,model);
   assert.equal(p.route?.route_uid,model.route_uid,host+' '+model.reality_role);
   assert.equal(p.major_class,route.major_class);
   assert.equal(p.subrange,route.subrange);
   assert.ok(game.categories.find(c=>c.code===route.major_class)?.children.some(m=>m.key===route.subrange),host+' '+route.archetype);
   assert.equal(real(undefined,model).subrange,model.reality_group);
   assert.equal(game({reality_role:model.reality_role}).route?.route_uid,route.route_uid);
   assert.ok(!p.unclassified&&!p.unmapped);
   targets.add(route.route_uid);
  }
  const first=state.models[0],other=[...targets][1];
  const pin={...first,model_route_links:{[host]:{route_uid:other}}};
  assert.equal(game(undefined,pin).route.route_uid,other);
  assert.equal(game(undefined,{...pin,mapping_disabled:true}).major_class,'unmapped');
  assert.equal(game(undefined,{route_uid:other}).route.route_uid,other);
  assert.equal(game(undefined,{}).major_class,'X');
  state.project.role_links={[host]:{[first.reality_role]:[other]}};
  assert.equal(modelPositionResolver(state,'game')(undefined,first).route.route_uid,other);
  state.project.role_links[host][first.reality_role]=[];
  const missing=modelPositionResolver(state,'game')(undefined,first);
  assert.ok(missing.unmapped&&!missing.unclassified&&!missing.route);
  assert.equal(modelPositionResolver(state,'reality')(undefined,first).subrange,first.reality_group);
  console.log('PASS',host,state.models.length,'real roles to',targets.size,'game positions');
 }
}finally{rmSync(temp,{recursive:true,force:true})}
