import {mkdir,readFile,rename,writeFile} from 'node:fs/promises';
import {mkdirSync,writeFileSync,renameSync} from 'node:fs';
import {join} from 'node:path';

// The desktop server chooses a different port on every launch.
export function registerFlagYears(ipc,win,profile){
 registerPreferences(ipc,win,profile);
 const file=join(profile,'flag-years.json');
 ipc.handle('flag-years-load',async event=>{
   if(event.sender!==win.webContents)return false;
   return (await readFile(file,'utf8').catch(()=>''))==='true';
 });
 ipc.handle('flag-years-save',async (event,value)=>{
   if(event.sender!==win.webContents||typeof value!=='boolean')throw Error('Invalid flag preference');
   await mkdir(profile,{recursive:true});
   await writeFile(file+'.tmp',String(value),'utf8');
   await rename(file+'.tmp',file);
 });
}

const preferenceKeys=new Set(['manager.advanced','hio4-single-expand','hio4-multi-roles','hio4-country-language',
 'hio4-theme','hio4-palette','hio4-colors','hio4-colors-gpt','hio4.preview.limits.v1',
 'hio4-navigation-width','hio4-editor-width','hio4-gallery-language']);
function registerPreferences(ipc,win,profile){
 const file=join(profile,'ui-preferences.json');
 const values=Object.create(null);
 const valid=(key,v)=>preferenceKeys.has(key)&&typeof v==='string'&&v.length<=8192;
 const trusted=e=>e.sender===win.webContents&&e.senderFrame===win.webContents.mainFrame;
 ipc.handle('ui-preferences-load',async e=>{
  if(!trusted(e))return {};
  try{
   const stored=JSON.parse(await readFile(file,'utf8'));
   for(const [k,v] of Object.entries(stored))if(valid(k,v)||(preferenceKeys.has(k)&&v===null))values[k]=v;
  }catch{/* First launch or unreadable preferences. */}
  return values;
 });
 ipc.on('ui-preference', (e,key,value)=>{
  if(!trusted(e)||!preferenceKeys.has(key)||(value!==null&&!valid(key,value)))return;
  values[key]=value;
  try{
   mkdirSync(profile,{recursive:true});
   writeFileSync(file+'.tmp',JSON.stringify(values),'utf8');
   renameSync(file+'.tmp',file);
  }catch(err){console.warn('Unable to persist UI preferences',err.message)}
 });
}
