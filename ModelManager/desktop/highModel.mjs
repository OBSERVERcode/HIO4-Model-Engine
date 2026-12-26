import {execFile} from 'node:child_process';
import {promisify} from 'node:util';
import {basename,dirname,extname,isAbsolute,join,relative,sep} from 'node:path';
import {existsSync} from 'node:fs';
import {mkdtemp,readFile,readdir,realpath,rm,stat} from 'node:fs/promises';
import {tmpdir} from 'node:os';

const run=promisify(execFile);
// No file names or collection names are interpolated into executable code.
const convert=String.raw`
import bpy,sys
out,name=sys.argv[sys.argv.index('--')+1:]
if name:
    col=bpy.data.collections.get(name)
    if not col: raise ValueError('COLLECTION_NOT_FOUND')
    def reveal(layer):
        if layer.collection==col or col in layer.collection.children_recursive or layer.collection in col.children_recursive:
            layer.exclude=False
            layer.hide_viewport=False
            layer.collection.hide_viewport=False
            layer.collection.hide_select=False
            for child in layer.children: reveal(child)
    reveal(bpy.context.view_layer.layer_collection)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    # Visibility changes can invalidate the live collection iterator.
    meshes=[o for o in col.all_objects if o and o.type=='MESH' and o.name in bpy.context.view_layer.objects]
    if not meshes: raise ValueError('COLLECTION_NOT_FOUND')
    for obj in meshes:
        obj.hide_select=False
        obj.hide_viewport=False
        obj.hide_render=False
        obj.hide_set(False)
        obj.select_set(True)
    bpy.context.view_layer.update()
    if set(bpy.context.selected_objects)!=set(meshes): raise ValueError('SELECTION_FAILED')
    bpy.context.view_layer.objects.active=meshes[0]
bpy.ops.export_scene.gltf(filepath=out,export_format='GLB',use_selection=bool(name),use_visible=not name,export_animations=False,export_yup=True,export_extras=False)
`;
async function locateBlender(){
 const programs=process.env.ProgramFiles||'C:/Program Files';
 const foundation=join(programs,'Blender Foundation');
 const versions=await readdir(foundation).catch(()=>[]);
 const installed=versions.filter(v=>/^Blender [\d.]+$/.test(v)).sort((a,b)=>b.localeCompare(a,'en',{numeric:true}))
   .map(v=>join(foundation,v,'blender.exe')).find(existsSync);
 if(installed)return installed;
 const steam=new Set([join(process.env['ProgramFiles(x86)']||'C:/Program Files (x86)','Steam')]);
 if(process.platform==='win32'){
   const reg=join(process.env.SystemRoot||'C:/Windows','System32','reg.exe');
   const result=await run(reg,['query','HKCU\\Software\\Valve\\Steam','/v','SteamPath'],{windowsHide:true,timeout:4000}).catch(()=>null);
   const root=result?.stdout.match(/SteamPath\s+REG_SZ\s+([^\r\n]+)/i)?.[1].trim();
   if(root&&/^[a-z]:[\\/]/i.test(root))steam.add(root);
 }
 const libraries=new Set(steam);
 for(const root of steam){
   const config=await readFile(join(root,'steamapps','libraryfolders.vdf'),'utf8').catch(()=>'');
   for(const match of config.matchAll(/"path"\s+"([A-Za-z]:[\\/][^"]+)"/gi))libraries.add(match[1].replaceAll('\\\\','\\'));
 }
 return [...libraries].map(root=>join(root,'steamapps/common/Blender/blender.exe')).find(existsSync);
}
const limit=512*1024*1024;
async function readModel(path,budget=limit){
 const info=await stat(path);
 if(!info.isFile())throw Error('UNSUPPORTED');
 if(info.size>budget)throw Error('TOO_LARGE');
 const bytes=await readFile(path);
 if(bytes.length>budget)throw Error('TOO_LARGE');
 return bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
}

// Resolve only declared local companions under the selected model's directory.
async function readGltf(path,geometryOnly){
 const bytes=await readModel(path);
 const document=JSON.parse(new TextDecoder().decode(bytes));
 const root=await realpath(dirname(path)),assets=new Map();
 let budget=limit-bytes.byteLength;
 for(const [items,allowed] of [[document.buffers,/\.bin$/i],[geometryOnly?[]:document.images,/\.(png|jpe?g|webp)$/i]]){
   for(const {uri} of items||[]){
     if(uri===undefined||/^data:/i.test(uri))continue;
     const file=decodeURIComponent(uri).replaceAll('\\','/');
     if(!file||file.startsWith('/')||/[:?#\x00-\x1f]/.test(file)||file.split('/').includes('..')||!allowed.test(file))
       throw Error('INVALID_COMPANION');
     if(assets.has(uri))continue;
     if(assets.size>=1024)throw Error('TOO_LARGE');
     const source=await realpath(join(root,file)).catch(()=>{throw Error('MISSING_COMPANION');});
     const rel=relative(root,source);
     if(isAbsolute(rel)||rel==='..'||rel.startsWith('..'+sep)||!allowed.test(source))throw Error('INVALID_COMPANION');
     const part=await readModel(source,budget);
     budget-=part.byteLength;
     assets.set(uri,part);
   }
 }
 return {name:basename(path),bytes,assets:[...assets]};
}

async function droppedPath(path){
 if(typeof path!=='string'||!isAbsolute(path))throw Error('INVALID_REQUEST');
 if(!(await stat(path)).isDirectory())return path;
 const entries=await readdir(path,{withFileTypes:true});
 for(const extension of ['.glb','.gltf','.obj']){
   const matches=entries.filter(e=>e.isFile()&&extname(e.name).toLowerCase()===extension);
   if(matches.length===1)return join(path,matches[0].name);
   if(matches.length>1)break;
 }
 throw Error('CHOOSE_ONE');
}

export function registerHighModel({ipcMain,dialog,findBlender=locateBlender},window,isEnglish){
 let blender,pending,active=false;
 ipcMain.handle('render-source',async(event,collection='',source=null,geometryOnly=false)=>{
   if(event.sender!==window.webContents||event.senderFrame!==window.webContents.mainFrame||
      typeof collection!=='string'||collection.length>255||active)throw Error('INVALID_REQUEST');
   active=true;
   const en=isEnglish();
   try{
     const select=async(title,extensions)=>{
       const result=await dialog.showOpenDialog(window,{title,properties:['openFile'],filters:[{name:title,extensions}]});
       return result.canceled?undefined:result.filePaths[0];
     };
     const retry=source==='retry';
     const path=retry?pending:source===null?await select(en?'Choose high-poly source':'选择高模文件',['gltf','glb','obj','blend']):await droppedPath(source);
     if(!path)return null;
     const name=basename(path),ext=extname(path).toLowerCase();
     if(!retry)pending=undefined;
     if(ext==='.gltf')return await readGltf(path,geometryOnly===true);
     if(ext==='.glb'||ext==='.obj')return {name,bytes:await readModel(path)};
     if(ext!=='.blend')throw Error('UNSUPPORTED');
     if(!blender||!existsSync(blender))blender=await findBlender();
     if(!blender){
       pending=path;
       if(!retry)throw Error('BLENDER_REQUIRED');
       const exe=await select(en?'Choose installed Blender (blender.exe)':'选择已安装的 Blender（blender.exe）',['exe']);
       if(!exe)throw Error('BLENDER_REQUIRED');
       if(basename(exe).toLowerCase()!=='blender.exe')throw Error('BLENDER_REQUIRED');
       blender=exe;
     }
     pending=undefined;
     const dir=await mkdtemp(join(tmpdir(),'pro-render-'));
     try{
       const out=join(dir,'model.glb');
       await run(blender,['--background','--factory-startup','--disable-autoexec',path,'--python-exit-code','1',
          '--python-expr',convert,'--',out,collection.trim()],{cwd:dir,windowsHide:true,timeout:240000,maxBuffer:8*1024*1024});
       return {name,bytes:await readModel(out)};
     }catch(e){
       if(e.message==='TOO_LARGE')throw e;
       throw Error((e.stdout+e.stderr).includes('ValueError: COLLECTION_NOT_FOUND')?'COLLECTION_NOT_FOUND':'BLENDER_FAILED');
     }finally{await rm(dir,{recursive:true,force:true});}
   }finally{active=false;}
 });
}
