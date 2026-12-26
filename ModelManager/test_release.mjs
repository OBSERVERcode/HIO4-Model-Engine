import {readFileSync,mkdtempSync, readdirSync,statSync,rmSync,existsSync} from 'node:fs';
import {copyFileSync,writeFileSync,cpSync,mkdirSync} from 'node:fs';
import {openAsBlob} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {isDeepStrictEqual} from 'node:util';
import assert from 'node:assert/strict';
const root=resolve(process.argv[2]||'.');
const dir=mkdtempSync(join(tmpdir(),'manager-安全-'));
process.env.HIO4_MANAGER_DATA=dir;
// Check path selection without touching either live library or starting a packaged application.
async function checkLocations(){
 const saved=process.argv.slice();
 delete process.env.HIO4_MANAGER_DATA;
 try{
  for(const layout of ['installed','desktop','legacy']){
   const base=join(dir,'install '+layout);
   const code=layout==='installed'?join(base,'resources','app'):base;
   cpSync(join(root,'server'),join(code,'server'),{recursive:true});
   if(layout==='installed'){
    mkdirSync(join(code,'runtime'));
    writeFileSync(join(code,'runtime','python.exe'),'');
   }
   process.argv=[...saved.slice(0,2),'--development',...(layout==='legacy'?['--workspace-data']:[])];
   const service=await import(pathToFileURL(join(code,'server/index.mjs')));
   const expected=join(base,layout==='legacy'?'data':'userdata');
   assert.equal(service.projectFolder,join(expected,'projects'));
   assert.equal(service.templateFolder,join(expected,'project_files'));
   assert.equal(service.knowledgeFolder,join(expected,'knowledge'));
   mkdirSync(expected,{recursive:true});
   writeFileSync(join(expected,'project-tabs.json'),JSON.stringify({open:[],active:'',fresh:[],items:[]}));
   const local=await service.startServer(0);
   try{
    assert.ok(existsSync(service.projectFolder));
    assert.ok(existsSync(service.templateFolder)&&existsSync(service.knowledgeFolder));
    assert.deepEqual(readdirSync(service.projectFolder),[]);
    const res=await fetch('http://127.0.0.1:'+local.address().port+'/api/bridge',{
     method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'load'})});
    assert.equal((await res.json()).ok,false);
   }finally{local.close();}
  }
  console.log('PASS install, source, legacy paths and empty restart');
 }finally{process.argv=saved;process.env.HIO4_MANAGER_DATA=dir;}
}
await checkLocations();
const portable=join(root,'runtime','python.exe');
const python=existsSync(portable)?portable:'python';
if(python!=='python'){
 process.env.PATH=join(process.env.SystemRoot,'System32');
 process.env.PYTHONHOME=process.env.PYTHONPATH=process.env.NODE_PATH='';
 process.env.HIO4_MANAGER_PYTHON='missing-python.exe';
}
const {startServer,projectCopy}=await import(pathToFileURL(join(root,'server/index.mjs')));
const server=await startServer(0);
const uri='http://127.0.0.1:'+server.address().port+'/api/';
async function post(method,body,fail=false){
 const response=await fetch(uri+method,{method:'POST',body,headers:{'Content-Type':method==='open'?'application/octet-stream':'application/json'}});
 const data=await response.json();
 assert.equal(data.ok,!fail,data.error);
 return data.result;
}
const call=(action,params={})=>post('bridge',JSON.stringify({action,...params}));
const active=async()=>(await post('tabs',JSON.stringify({action:'list'}))).active;
try{
 const init=await call('init',{name:'安全验证',host_kind:'vanilla'});
 const initial=await active();
 const knowledge=await call('knowledge_library');
 assert.equal(knowledge.designations['M48 Patton'].year,1952);
 const name=join(dir,'project_files','desktop.sqlite');
 const {registerFileActions}=await import(pathToFileURL(join(root,'desktop/projectFiles.mjs')));
 const sender={mainFrame:{}};
 let invoke,chosen=name;
 registerFileActions({ipcMain:{handle:(_,handler)=>{invoke=handler;}},dialog:{
   showSaveDialog:async(_win,options)=>{
     assert.equal(options.defaultPath,join(dir,'project_files','Project-'+initial.slice(0,8)+'.sqlite'));
     return {canceled:false,filePath:chosen};
   }
 }},{webContents:sender},()=>false);
 const saveCopy=()=>invoke({sender,senderFrame:sender.mainFrame},initial,'copy');
 assert.equal(await saveCopy(),name);
 chosen=join(dir,'projects',initial,'project.sqlite');
 await assert.rejects(saveCopy(),/不能覆盖/);
 chosen=join(dir,'knowledge','official_appearances_v1.sqlite');
 await assert.rejects(saveCopy(),/不能覆盖/);
 chosen=join(dir,'project_files','分组','second.sqlite');
 mkdirSync(join(dir,'project_files','分组'));
 assert.equal(await saveCopy(),chosen);
 const library=await call('project_library');
 assert.equal(library.folder,join(dir,'project_files'));
 assert.ok(library.items.some(i=>i.file==='desktop.sqlite'&&!i.local_id));
 assert.ok(library.items.some(i=>i.file==='分组/second.sqlite'));
 console.log('PASS desktop Save As, managed protections and library listing');
 const patch=await call('init',{name:'补丁实验',host_kind:'rt56'});
 // Dependencies provide physical files only. Do not silently accept their entity declarations.
 const game=join(dir,'fixture');
 mkdirSync(join(game,'gfx','entities'),{recursive:true});
 mkdirSync(join(game,'common'));
 writeFileSync(join(game,'hoi4'),'');
 writeFileSync(join(game,'gfx','entities','fixture.asset'),'entity = { name = M109_entity pdxmesh = test_mesh }');
 writeFileSync(join(game,'gfx','entities','fixture.gfx'),'objectTypes = { pdxmesh = { name = test_mesh file = "gfx/entities/test.mesh" } }');
 writeFileSync(join(game,'gfx','entities','test.mesh'),'fixture');
 writeFileSync(join(game,'gfx','sample.dds'),'DDS ');
 patch.state.project.game_root=game;
 patch.state.project.cross_native='原生池 = { 国家 = USA 装备 = light_tank_chassis 模型 = { M109_entity } }';
 const target=await call('save',{state:patch.state,revision:0});
 await assert.rejects(call('plugin_export',{cross:true,all_active:true,revision:target.state.project.revision}),/Missing definition: entity M109_entity/);
 target.state.project.cross_native='原生池 = { 国家 = USA 装备 = light_tank_chassis 图标 = { gfx/sample.dds } }';
 const linked=await call('save',{state:target.state,revision:target.state.project.revision});
 const result=await call('plugin_export',{cross:true,all_active:true,revision:linked.state.project.revision});
 assert.deepEqual(result.dependencies,['The Road to 56']);
 console.log('PASS packaged compiler');
 for(const size of [50,100,200]){
  const db=join(dir,size+'.sqlite');
  await projectCopy(initial,db);
  execFileSync(python,['-B','-c',"import sqlite3,sys;db=sqlite3.connect(sys.argv[1]);db.execute('CREATE TABLE padding(data BLOB)');db.execute('INSERT INTO padding VALUES(zeroblob(?))',(int(sys.argv[2])*1048576,));db.commit();db.close()",db,String(size)]);
  const opened=await post('open',await openAsBlob(db));
  assert.equal(opened.state.project.revision,init.state.project.revision);
  assert.equal(opened.state.project.project_uid,init.state.project.project_uid);
  console.log('PASS open',size,statSync(db).size);
 }
 const id=await active();
 await post('open',Buffer.from('SQLite format 3\0bad'),true);
 assert.equal(await active(),id);
 let {state}=await call('init',{name:'可恢复'});
 const key=await active();
 for(let i=1;i<=4;i++){
  state.project.name='修改'+i;
  ({state}=await call('save',{state,revision:state.project.revision}));
 }
 const folder=join(dir,'backups',key);
 const copies=readdirSync(folder).filter(f=>f.endsWith('.sqlite')).sort();
 assert.equal(copies.length,3);
 const restored=await post('open',await openAsBlob(join(folder,copies.at(-1))));
 assert.equal(restored.state.project.name,'修改3');
 console.log('PASS rollback copies, damaged upload isolation');
 const backup=(action,token,fail=false)=>post('tabs',JSON.stringify({action,id:key,token}),fail);
 const list=await backup('backup_list');
 assert.equal(list.verified,true);
 assert.deepEqual(list.rows.map(r=>r.revision),[3,2,1]);
 const original=join(dir,'projects',key,'project.sqlite');
 const unchanged=readFileSync(original);
 const recovered=await backup('backup_restore',list.rows[0].token);
 assert.notEqual(recovered.active,key);
 assert.ok(recovered.open.includes(key));
 const loaded=await call('load');
 assert.equal(loaded.state.project.name,'修改3');
 assert.ok(loaded.state.project.output_dir.includes(recovered.active));
 assert.deepEqual(readFileSync(original),unchanged);
 await backup('backup_restore','../project.sqlite',true);
 copyFileSync(join(dir,'projects',initial,'project.sqlite'),join(folder,copies[0]));
 writeFileSync(join(folder,copies[2]),'damaged');
 const bad=await backup('backup_list');
 assert.ok(bad.rows[0].error&&bad.rows[2].error);
 await backup('backup_restore',list.rows[0].token,true);
 assert.equal(await active(),recovered.active);
 writeFileSync(original,'damaged');
 const offline=await backup('backup_list');
 assert.equal(offline.verified,false);
 await backup('backup_restore',offline.rows[1].token);
 assert.equal((await call('load')).state.project.name,'修改2');
 assert.equal(readFileSync(original,'utf8'),'damaged');
 console.log('PASS isolated recovery, wrong identity, corrupt primary and stale snapshot');
 if(process.argv.includes('--samples')){
  const files=readdirSync('data',{recursive:true}).filter(p=>p.endsWith('project.sqlite')).map(p=>resolve('data',p));
  files.push(fileURLToPath(new URL('../SharingLab/runs/20261218-145221-547415/SharingLab.sqlite',import.meta.url)));
  assert.ok(files.length>=4);
  function check(actual,expected,revision){
   assert.deepEqual(actual.errors,[]);
   assert.equal(actual.state.project.revision,revision);
   assert.deepEqual(actual.numbers,expected.numbers);
   for(const field of new Set([...Object.keys(expected.state),...Object.keys(actual.state)])){
    const normalize=s=>field==='project'?{...s.project,revision:0,output_dir:''}:s[field];
    assert.ok(isDeepStrictEqual(normalize(actual.state),normalize(expected.state)),field+' mismatch');
   }
  }
  for(const src of files){
   const copy=join(dir,'sample.sqlite');
   execFileSync(python,['-B','-c',"from pathlib import Path;import sqlite3,sys;src=sqlite3.connect(Path(sys.argv[1]).resolve().as_uri()+'?mode=ro',uri=True);dest=sqlite3.connect(sys.argv[2]);src.backup(dest);dest.close()",src,copy]);
   console.log('Sample',statSync(copy).size);
   const a=await post('open',await openAsBlob(copy));
   assert.equal(a.errors.length,0);
   const revision=a.state.project.revision;
   if(process.argv.includes('--export-samples')){
    const review=await call('plugin_export',{cross:true,all_active:true,preview_only:true,revision});
    assert.ok(review.preview&&!review.path);
    const out=await call('plugin_export',{cross:true,all_active:true,revision});
    for(const key of ['models','managed','native','unmapped_count','native_fallbacks','model_only_fallbacks','dependencies'])
      assert.deepEqual(review[key],out[key],key);
    assert.equal(review.entries.length,out.managed+out.native+out.unmapped_count);
    assert.equal(review.entries.filter(r=>r.mode==='skipped').length,out.unmapped_count);
    assert.equal(review.entries.filter(r=>r.mode==='managed').length,out.managed);
    console.log('PASS assignment check',review.entries.length,review.unmapped_count);
    const audit=JSON.parse(readFileSync(join(out.path,'bindings.json'),'utf8'));
    const missing=audit.filter(row=>row.icon_issue);
    assert.equal(out.model_only_fallbacks,missing.length);
    assert.ok(missing.every(row=>row.export_mode==='models'&&!row.alias));
    assert.equal(out.managed+out.native,audit.length);
    const manual=audit.filter(row=>row.name==='Luchs A1'&&row.equipment==='wheeled_tank_chassis_3'&&row.rule.countries?.split(' ').includes('GER'));
    assert.ok(manual.every(row=>!('weight' in row.rule)&&row.weight===row.iconWeight));
    if(missing.length||out.unmapped_count){
     const csv=readFileSync(join(out.path,'issues.csv'),'utf8');
     assert.equal(csv.split('仅导出模型').length-1,missing.length);
     assert.equal(csv.split('保留在项目中，本次未导出').length-1,out.unmapped_count);
    }
    console.log('PASS full export',out.models,out.managed,out.native,missing.length,out.unmapped_count);
   }
   const changed=structuredClone(a);
   changed.state.project.name='历史回归-'+revision;
   changed.state.project.cross_native=(changed.state.project.cross_native||'')+'\n国家组 = { ID = history_check 国家 = { CAN USA } }';
   const edited=await call('save',{state:changed.state,revision});
   check(edited,changed,revision+1);
   async function reopen(expected,rev){
    const saved=join(dir,await active()+'.sqlite');
    await projectCopy(await active(),saved);
    const next=await post('open',await openAsBlob(saved));
    check(next,expected,rev);
    assert.notEqual(next.state.project.output_dir,expected.state.project.output_dir);
   }
   await reopen(edited,revision+1);
   const undone=await call('undo',{revision:revision+1});
   check(undone,a,revision+2);
   await reopen(undone,revision+2);
   const redone=await call('redo',{revision:revision+2});
   check(redone,edited,revision+3);
   await reopen(redone,revision+3);
   console.log('PASS edit/copy/undo/redo/reopen',statSync(copy).size,a.state.models.length,a.state.resources.length);
  }
 }
}finally{
 server.close();
 rmSync(dir,{recursive:true,force:true,maxRetries:5});
}
