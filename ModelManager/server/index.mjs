import {projects} from './projects.mjs';
import http from 'node:http';
import {open,rm,realpath} from 'node:fs/promises';
import { spawn } from 'node:child_process';
import { createReadStream, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve, relative, isAbsolute } from 'node:path';
import { randomUUID } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { ddsToPng } from './ddsPreview.mjs';
import { analyzeGameLabels, analyzeAssetIssue, analyzeHostIssue, readAssetAiSettings, saveAssetAiSettings } from './assetAi.mjs';

const root = resolve(import.meta.dirname, '..');
const portable=existsSync(join(root,'runtime','python.exe'));
const userProfile=portable||(process.argv.includes('--development')&&!process.argv.includes('--workspace-data'));
// Bundled code lives in <install>/resources/app. Keep user projects outside the application payload.
const installRoot=portable?resolve(root,'../..'):root;
const defaultData=join(installRoot,'userdata');
const legacy=!portable&&process.argv.includes('--workspace-data');
const data=process.argv.includes('--smoke-test')?join(process.env.TEMP||process.env.TMP,'HIO4-smoke-'+process.pid,'data')
  :resolve(process.env.HIO4_MANAGER_DATA||(legacy?join(root,'data'):defaultData));
const workspace = root;
const python = portable?join(root,'runtime','python.exe'):process.env.HIO4_MANAGER_PYTHON || 'python';
const bridge = join(root, 'kernel', 'hio4_bridge.py');
const dist = join(root, 'dist');
const currentFile = join(data, 'current.txt');
export const projectFolder=join(data,'projects');
// Manual workspaces have their own tabs, but share the default template library.
const templateData=process.argv.includes('--release-tests')&&process.argv.includes('--development')
  ?defaultData:data;
export const templateFolder=join(templateData,'projects');
let tabs;
function within(path, base) { const target = resolve(path); return target.startsWith(resolve(base) + '\\'); }

function send(res, status, body, type = 'application/json; charset=utf-8') {
  res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-store' });
  res.end(type.startsWith('application/json') ? JSON.stringify(body) : body);
}

async function body(req, limit = 24 * 1024 * 1024) {
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > limit) throw new Error('请求文件过大');
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}

function callBridge(query) {
  return new Promise((finish, reject) => {
    const child = spawn(python, ['-B','-X','utf8',bridge], {
      cwd: workspace,
      env: { ...process.env, HIO4_WORKSPACE: workspace, HIO4_MANAGER_DATA:data, HIO4_TEMPLATE_DATA:templateData, HIO4_STUDIO_DATA:data, PYTHONHOME: '', PYTHONPATH: '', PYTHONNOUSERSITE: '1' },
      windowsHide: true,
      shell: false,
    });
    let out = '';
    let err = '';
    child.stdout.setEncoding('utf8');
    child.stderr.setEncoding('utf8');
    child.stdout.on('data', part => { out += part; });
    child.stderr.on('data', part => { err += part; });
    child.on('error', reject);
    child.on('close', code => {
      try {
        if (code !== 0 && !out) throw new Error(err || `Python 退出代码 ${code}`);
        finish(JSON.parse(out));
      } catch (error) { reject(error); }
    });
    child.stdin.end(JSON.stringify(query));
  });
}

// Desktop file locations are resolved only from live workspace IDs.
export function fileProject(id){
  const item=tabs.list().items.find(i=>i.id===id);
  if(!item)throw Error('项目不存在');
  return {path:tabs.get(id),backups:join(data,'backups',id),name:item.name,managed:dest=>within(dest.toLowerCase(),data.toLowerCase())};
}
export async function projectCopy(id,target,changes){
  const answer=await callBridge({action:'desktop_copy',db:fileProject(id).path,target,changes});
  if(!answer.ok)throw Error(answer.error);
}

const allowed = new Set(['discard_changes','check_saved','find_rt56','find_tech60','find_kr','find_utt', 'init', 'load', 'save', 'delete', 'delete_preview', 'undo', 'redo', 'preview', 'reorder_preview', 'scan', 'plugin_export', 'local_mod', 'match_utt_icons', 'import_preview', 'import', 'physical_import', 'scene_inspect', 'scene_save', 'scene_export', 'export', 'route_inspect', 'source_catalog', 'source_scan', 'source_resolve',  'asset_game_library', 'asset_scan', 'asset_detail', 'asset_export']);

allowed.add('sharing_options');
allowed.add('project_resources');
allowed.add('tier_tree');
allowed.add('export_effects');
allowed.add('export_presets');
allowed.add('host_switch_preview');
export async function startServer(port = 4318) {
  mkdirSync(projectFolder,{recursive:true});
  tabs=projects(data,currentFile);
  const firstRun=!existsSync(join(data,'project-tabs.json'))&&!tabs.list().items.length;
  if(firstRun&&userProfile){
    const target=join(data,'projects',randomUUID(),'project.sqlite');
    const init=await callBridge({action:'init',db:target,name:'新项目',host_kind:'vanilla'});
    if(!init.ok)throw Error(init.error);
    tabs.register(target,'新项目',true);
  }
  if (firstRun && !existsSync(currentFile) && !existsSync(tabs.get()) && existsSync(join(root, 'samples/utt.json'))) {
    const target=join(data,'projects',randomUUID(),'project.sqlite');
    const init=await callBridge({action:'seed_utt', db:target});
    if(!init.ok)throw Error(init.error);
    tabs.register(target,'UTT');
  }
const server = http.createServer(async (req, res) => {
  try {
    const origin='http://127.0.0.1:'+server.address().port;
    if(req.headers.host!==new URL(origin).host || (req.headers.origin && req.headers.origin!==origin && !['http://127.0.0.1:5173','http://localhost:5173'].includes(req.headers.origin)))return send(res,403,{ok:false,error:'Invalid local origin'});
    const url = new URL(req.url, origin);
    if (req.method === 'GET' && !url.pathname.startsWith('/api/')) {
      const requested = url.pathname === '/' ? 'index.html' : decodeURIComponent(url.pathname).replace(/^\/+/, '');
      const target = resolve(dist, requested);
      if (!within(target, dist) || !existsSync(target)) return send(res, 404, '页面不存在', 'text/plain; charset=utf-8');
      const type = target.endsWith('.html') ? 'text/html; charset=utf-8' : target.endsWith('.js') ? 'text/javascript; charset=utf-8' : target.endsWith('.css') ? 'text/css; charset=utf-8' : target.endsWith('.svg') ? 'image/svg+xml' : target.endsWith('.png') ? 'image/png' : 'application/octet-stream';
      return send(res, 200, readFileSync(target), type);
    }
    if(req.method==='POST'&&url.pathname==='/api/tabs'){
      const {action,id,token}=JSON.parse((await body(req,4096)).toString('utf8'));
      if(action==='backup_list'||action==='backup_restore'){
        if(req.headers['content-type']?.split(';')[0]!=='application/json')throw Error('请求格式无效');
        const source=fileProject(id).path;
        if(action==='backup_list')return send(res,200,await callBridge({action,db:source}));
        const dir=join(projectFolder,randomUUID()),target=join(dir,'project.sqlite');
        mkdirSync(projectFolder,{recursive:true});
        mkdirSync(dir);
        let registered=false;
        try{
          const answer=await callBridge({action,db:source,target,token});
          if(!answer.ok)return send(res,400,answer);
          const project=answer.result.state.project;
          const result=tabs.register(target,project.name,false,project.project_kind);
          registered=true;
          return send(res,200,{ok:true,result});
        }finally{
          if(!registered)await rm(dir,{recursive:true,force:true});
        }
      }
      if(action==='discard'&&req.headers['content-type']?.split(';')[0]!=='application/json')throw Error('请求格式无效');
      if(!['list','select','close','saved','discard'].includes(action))throw Error('无效的项目操作');
      return send(res,200,{ok:true,result:tabs[action](id)});
    }
    const db=tabs.get(url.searchParams.get('project'));
    const empty=!tabs.hasActive();
    if(empty&&!['/api/health','/api/bridge','/api/open'].includes(url.pathname))throw Error('项目标签已关闭');
    if (url.pathname === '/api/health') return send(res, 200, { ok: true, python, workspace });
    if(req.method==='POST'&&url.pathname==='/api/import-image'){
      if(!/^application\/json(?:\s*;|$)/i.test(req.headers['content-type']||''))throw Error('请求格式无效');
      const {path}=JSON.parse((await body(req,16384)).toString('utf8'));
      if(typeof path!=='string'||!isAbsolute(path)||!/\.(dds|tga)$/i.test(path))throw Error('请选择本地 DDS 或 TGA 文件');
      const file=await realpath(path);
      if(!/\.(dds|tga)$/i.test(file))throw Error('贴图格式不符');
      const handle=await open(file,'r');
      try{
        const stat=await handle.stat();
        if(!stat.isFile()||stat.size<18||stat.size>64*1024*1024)throw Error('贴图无效或超过 64 MB');
        const data=await handle.readFile();
        if(/\.dds$/i.test(file))return send(res,200,ddsToPng(data),'image/png');
        const w=data.readUInt16LE(12),h=data.readUInt16LE(14);
        if(![1,2,3,9,10,11].includes(data[2])||!w||!h||w>4096||h>4096||![8,16,24,32].includes(data[16]))throw Error('TGA 格式或尺寸无效');
        return send(res,200,data,'image/x-tga');
      }finally{await handle.close();}
    }
    if (req.method === 'POST' && url.pathname === '/api/model-preview') {
      const query=JSON.parse((await body(req,1024*1024)).toString('utf8'));
      const answer=await callBridge({action:'model_preview',db,model_uid:query.model_uid,scene:query.scene});
      if(!answer.ok)return send(res,400,answer);
      for(const [key,texture] of Object.entries(answer.result.textures)){
        try{
          const bytes=Buffer.from(texture.data,'base64');
          const png=texture.extension==='.dds'?ddsToPng(bytes):bytes;
          const mime=texture.extension==='.dds'||texture.extension==='.png'?'image/png':texture.extension==='.tga'?'image/x-tga':texture.extension==='.jpg'||texture.extension==='.jpeg'?'image/jpeg':null;
          if(!mime)throw Error('不支持的贴图格式');
          answer.result.textures[key]={extension:texture.extension==='.dds'?'.png':texture.extension,url:'data:'+mime+';base64,'+png.toString('base64')};
        }catch(error){answer.result.warnings.push('贴图解码失败：'+key+' '+String(error));delete answer.result.textures[key];}
      }
      return send(res,200,answer);
    }
    if(req.method==='GET'&&url.pathname==='/api/preparation-icon'){
      const result=await callBridge({action:'preparation_icon',db,choice:url.searchParams.get('choice'),uid:url.searchParams.get('uid')});
      if(!result.ok)throw Error(result.error);
      return send(res,200,ddsToPng(Buffer.from(result.result,'base64')),'image/png');
    }
    if (req.method === 'GET' && url.pathname === '/api/resource') {
      const loaded=await callBridge({action:'load',db});
      if(!loaded.ok) return send(res,400,loaded);
      const state=loaded.result.state;
      const resource=state.resources.find(r=>r.resource_uid===url.searchParams.get('uid'));
      const source=resource&&state.sources.find(s=>s.source_uid===resource.source_uid);
      if(!source)throw new Error('资源不存在');
      if(state.project.utt_assignment_version===2 && !state.sources.some(s=>s.name?.includes('3413890094')&&isAbsolute(s.root_path)))throw new Error('UTT folder unavailable');
      const target=resolve(source.root_path,resource.relative_path);
      if(!within(target,source.root_path))throw new Error('资源路径无效');
      const ext=target.split('.').pop().toLowerCase();
      if(ext==='dds'&&url.searchParams.get('preview')==='1')return send(res,200,ddsToPng(readFileSync(target)),'image/png');
      const types={png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',glb:'model/gltf-binary',obj:'text/plain',dds:'application/octet-stream',tga:'application/octet-stream'};
      if(!types[ext])throw new Error('该格式不支持直接预览');
      res.writeHead(200,{'Content-Type':types[ext],'Cache-Control':'no-store'});
      const stream=createReadStream(target);stream.on('error',()=>res.destroy());return stream.pipe(res);
    }
    if (req.method === 'GET' && url.pathname === '/api/export') {
      const answer = await callBridge({ action: 'export', db });
      if (!answer.ok) return send(res, 400, answer);
      const target = answer.result.path;
      res.writeHead(200, { 'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'Content-Disposition': 'attachment; filename="hio4-project.xlsx"', 'Cache-Control': 'no-store' });
      return createReadStream(target).pipe(res);
    }
    if (req.method === 'POST' && url.pathname === '/api/upload') {
      const bytes = await body(req);
      if (bytes.subarray(0, 2).toString() !== 'PK') throw new Error('请选择 XLSX 文件');
      const target = join(data, 'imports', `${randomUUID()}.xlsx`);
      mkdirSync(dirname(target), { recursive: true });
      writeFileSync(target, bytes);
      return send(res, 200, { ok: true, path: target });
    }
    if (req.method === 'POST' && url.pathname === '/api/open') {
      const limit=1024**3;
      if(Number(req.headers['content-length'])>limit)throw Error('项目文件超过 1 GiB');
      const dir=join(data,'projects',randomUUID());
      const target=join(dir,'project.sqlite');
      mkdirSync(join(data,'projects'),{recursive:true});
      mkdirSync(dir);
      let registered=false;
      try{
        const file=await open(target,'wx');
        try{
          let size=0,header=Buffer.alloc(0);
          for await(const chunk of req){
            size+=chunk.length;
            if(size>limit)throw Error('项目文件超过 1 GiB');
            if(header.length<16)header=Buffer.concat([header,chunk.subarray(0,16-header.length)]);
            await file.writeFile(chunk);
          }
          if(!req.complete||header.toString('latin1')!=='SQLite format 3\0')throw Error('请选择完整的 SQLite 项目数据库');
          await file.sync();
        }finally{await file.close();}
        const result=await callBridge({action:'open_copy',db:target});
        if(!result.ok)return send(res,400,result);
        const project=result.result.state.project;
        tabs.register(target,project.name,false,project.project_kind);
        registered=true;
        return send(res,200,result);
      }finally{
        if(!registered)await rm(dir,{recursive:true,force:true});
      }
    }
    if (req.method !== 'POST' || url.pathname !== '/api/bridge') return send(res, 404, { ok: false, error: '接口不存在' });
    const query = JSON.parse((await body(req,256*1024*1024)).toString('utf8'));
    if(empty&&!['project_library','from_project','open_library','init','find_utt','find_kr','find_rt56','find_tech60'].includes(query.action))
      throw Error('项目标签已关闭');
    if (typeof query.action === 'string' && (query.action.startsWith('asset_') ||
        ['host_preview', 'host_review', 'host_ai_analyze'].includes(query.action))) {
      const host = req.headers.host || '';
      const loopback = /^(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i.test(host);
      const origin = req.headers.origin;
      if (!loopback || (origin && origin !== 'http://' + host)
          || !/^application\/json(?:\s*;|$)/i.test(req.headers['content-type'] || '')) {
        return send(res, 403, {ok: false, error: 'Blocked resource request from a different origin.'});
      }
    }
    if (query.action === 'asset_ai_settings') {
      const result = query.settings ? await saveAssetAiSettings(data, query.settings) : await readAssetAiSettings(data);
      return send(res, 200, {ok: true, result});
    }
    if (query.action === 'game_label_review') {
      const result = await analyzeGameLabels(data, query.label, query.candidates, query.api_key);
      return send(res, 200, {ok:true, result});
    }
    if (query.action === 'asset_ai_analyze') {
      const {source_path, dependency_roots, game_root, use_game, entry, choices} = query;
      const answer = await callBridge({action: 'asset_detail', source_path, dependency_roots,
                                       game_root, use_game, entry, choices});
      if (!answer.ok) return send(res, 400, answer);
      const issue = answer.result.issues.find(item => item.id === query.issue_id);
      const result = await analyzeAssetIssue(data, issue, query.api_key);
      return send(res, 200, {ok: true, result});
    }
    if (query.action === 'host_ai_analyze') {
      const {options, route, service_year} = query;
      const config = await readAssetAiSettings(data);
      if (!config.enabled || (query.automatic && !config.autoHost)) {
        return send(res, 400, {ok: false, error: 'Host AI assistance is not enabled.'});
      }
      const preview = await callBridge({action: 'host_review', db, options, route, service_year});
      if (!preview.ok) return send(res, 400, preview);
      const {conflict, skill} = preview.result;
      const suggestion = await analyzeHostIssue(data, conflict, skill, query.api_key, query.automatic === true);
      return send(res, 200, {ok: true, result: {kind: conflict.kind, suggestion, skill}});
    }
    if(['project_library','open_library','from_project','saved_models','joint_export'].includes(query.action)){
      if(!/^application\/json(?:\s*;|$)/i.test(req.headers['content-type']||''))throw Error('请求格式无效');
      mkdirSync(projectFolder,{recursive:true});
      const saved=tabs.list();
      const excluded=[...saved.fresh,...saved.items.filter(item=>item.kind==='batch').map(item=>item.id)];
      if(query.action==='joint_export'){
        const result=await callBridge({action:'joint_export',db,excluded,revision:query.revision,list:query.list===true,keys:query.keys});
        return send(res,result.ok?200:400,result);
      }
      if(query.action==='saved_models'){
        const result=await callBridge({action:'saved_models',db,excluded,revision:query.revision,list:query.list===true,
          keys:query.keys,commit:query.commit===true});
        return send(res,result.ok?200:400,result);
      }
      if(query.action==='project_library'){
        const result=await callBridge({action:'project_library',excluded});
        return send(res,result.ok?200:400,result);
      }
      if(typeof query.key!=='string'||!/^[a-f0-9]{64}$/.test(query.key))throw Error('来源项目已变化，请刷新项目列表');
      const dir=join(projectFolder,randomUUID()),target=join(dir,'project.sqlite');
      mkdirSync(dir);
      let created=false;
      try{
        const result=await callBridge({action:query.action,db:target,excluded,key:query.key,name:query.name});
        if(!result.ok)return send(res,400,result);
        if(query.action==='open_library'){
          const project=result.result.state.project;
          tabs.register(target,project.name,false,project.project_kind);
          created=true;
          return send(res,200,{ok:true,result:tabs.list()});
        }
        tabs.register(target,result.result.name,true);
        created=true;
        return send(res,200,result);
      }finally{
        if(!created)await rm(dir,{recursive:true,force:true});
      }
    }
    if(['transfer_preparation','target_revision'].includes(query.action)){
      if(!/^application\/json(?:\s*;|$)/i.test(req.headers['content-type']||''))throw Error('请求格式无效');
      const target=tabs.existing(query.target_id);
      if(query.action==='target_revision'){
        const loaded=await callBridge({action:'load',db:target});
        if(!loaded.ok)throw Error(loaded.error);
        const {project_uid,revision}=loaded.result.state.project;
        return send(res,200,{ok:true,result:{target_uid:project_uid,target_revision:revision}});
      }
      const result=await callBridge({...query,db,target});
      return send(res,result.ok?200:400,result);
    }
    if (query.action==='from_preparation'||query.action==='new_batch') {
      const batch=query.action==='new_batch';
      const from=tabs.list().items.find(i=>i.id===url.searchParams.get('project'));
      if(batch)query.name='批量导入 · '+(from?.kind==='batch'?from.name.replace(/^批量导入 · /,''):from?.name||'Mod');
      const target=join(data,'projects',randomUUID(),'project.sqlite');
      const result=await callBridge({...query,db,target});
      if(result.ok)tabs.register(target,result.result.name,true,batch?'batch':'',from?.origin||from?.id);
      return send(res,result.ok?200:400,result);
    }
    if (!allowed.has(query.action) && !['host_preview','host_review','route_discover','route_resolve','model_tech_choices','interface_catalog','interface_host_art','interface_source','interface_pools','batch_empty','preparation_load','preparation_scan','preparation_save','preparation_merge','preparation_clear','preparation_recheck'].includes(query.action)) return send(res, 400, { ok: false, error: '操作不受支持' });
    const dbPath = ['init'].includes(query.action) ? join(data, 'projects', randomUUID(), 'project.sqlite') : db;
    if (['import', 'import_preview'].includes(query.action) && (!query.path || !resolve(query.path).startsWith(join(data, 'imports')))) throw new Error('导入文件必须先上传');
    const answer = await callBridge({ ...query, db: dbPath });
    if(answer.ok){
      if(query.action==='interface_host_art'){
        for(const name of ['tech','production','blueprint','backdrop']){
          const art=answer.result[name];
          if(!art?.data)continue;
          try{
            const data=Buffer.from(art.data,'base64');
            const png=art.texturefile.toLowerCase().endsWith('.dds')?ddsToPng(data):data;
            art.url='data:image/png;base64,'+png.toString('base64');
          }catch{answer.result[name]=null;}
          delete art.data;
        }
      }
      if(query.action==='init')tabs.register(dbPath,answer.result.state.project.name,true);
      else if(query.action==='discard_changes')tabs.name(dbPath,answer.result.name);
      else if(answer.result?.state?.project && ['load','save','undo','redo'].includes(query.action))
        tabs.name(dbPath,answer.result.state.project.name);
    }
    return send(res, answer.ok ? 200 : 400, answer);
  } catch (error) {
    return send(res, 400, { ok: false, error: error.message || String(error) });
  }
});
return new Promise((resolve, reject) => {
  server.once('error', reject);
  server.listen(port, '127.0.0.1', () => resolve(server));
});
}

if (process.argv[1] && import.meta.url === pathToFileURL(resolve(process.argv[1])).href) {
  startServer().then(() => console.log('HIO4 API: http://127.0.0.1:4318')).catch(error => { console.error(error); process.exitCode = 1; });
}
