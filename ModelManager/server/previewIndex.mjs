// Each entry belongs to a validated working database, never a project UID
// (Save As copies can share IDs). Do not reuse across SQLite transactions.
import {existsSync,statSync} from 'node:fs';

function stamp(db){
  if(existsSync(db+'-wal')||existsSync(db+'-journal'))return null;
  const stat=statSync(db,{bigint:true,throwIfNoEntry:false});
  return stat ? {version:stat.mtimeNs+':'+stat.size,ino:stat.ino} : null;
}

function own(table,key){
  return typeof key==='string'&&table&&Object.hasOwn(table,key)?table[key]:undefined;
}

export function modelRequest(index,uid){
  if(!index || (index.hasDraft&&!index.draft))return;
  const seen=new Set();
  for(;;){
    if(seen.has(uid))throw Error('外观复用循环');
    seen.add(uid);
    const row=own(index.draft?.models,uid)??own(index.models,uid);
    if(!row)return;
    if(row.reuse_model_uid){uid=row.reuse_model_uid;continue;}
    const recipe=row.source_recipe;
    // Legacy resources, physical scenes and special host resolution retain
    // the full bridge. Only the selected recipe crosses IPC on the fast path.
    if(!recipe?.entity||recipe.scene)return;
    return {action:'indexed_model',recipe,override:row.source_mesh_override,
      context:{project:{utt_assignment_version:index.utt?2:null},sources:index.utt?index.sources:[]}};
  }
}

export function iconRequest(draft,uid,choice){
  const recipe=own(draft?.models,uid)?.source_recipe;
  const card=choice?own(draft?.choices,choice):own(draft?.icons,uid);
  if(recipe?.source_path&&card?.icon_path)return {action:'indexed_icon',recipe,card,package:own(draft.choices,card.icon_path)?.package};
}

export function previewIndexes(bridge){
  const entries=new Map(),pending=new Map();
  function current(db){
    const s=stamp(db),entry=entries.get(db);
    if(s&&entry?.version===s.version&&entry.ino===s.ino)return entry;
    entries.delete(db);
  }
  function remember(db,part,value){
    const s=stamp(db);
    if(!s||s.version!==value.version)return;
    const entry=current(db)??s;
    if(part==='main'){
      // Preserve first-match lookup in older projects with duplicate entries.
      value.byResource=new Map(value.resources.map(r=>[r.resource_uid,r]).reverse());
      value.bySource=new Map(value.sources.map(s=>[s.source_uid,s]).reverse());
    }
    entry[part]=value;
    entries.delete(db);
    entries.set(db,entry);
    if(entries.size>12)entries.delete(entries.keys().next().value);
  }
  async function read(db,part){
    const hit=current(db)?.[part];
    if(hit)return hit;
    const s=stamp(db);
    if(!s)return;
    const key=JSON.stringify([db,part,s.version,String(s.ino)]);
    if(!pending.has(key)){
      const work=bridge({action:part==='main'?'preview_index':'preview_draft',db}).then(answer=>{
        if(!answer.ok)throw Error(answer.error);
        remember(db,part,answer.result);
      }).finally(()=>pending.delete(key));
      pending.set(key,work);
    }
    await pending.get(key);
    return current(db)?.[part];
  }
  return {
    remember,
    forget:db=>entries.delete(db),
    draft:db=>read(db,'draft'),
    async get(db,withDraft=false){
      const main=await read(db,'main');
      if(!main)return;
      const draft=withDraft&&main.hasDraft?await read(db,'draft'):undefined;
      if(current(db)?.main===main)return {...main,draft};
    }
  };
}
