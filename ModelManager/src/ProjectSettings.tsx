import {useMemo,useState} from 'react';
import {Text} from '@fluentui/react-components';
import {t} from './i18n';
import {ModPicker} from './ModPicker';
import type {Row,Snapshot,State} from './api';
import type {ModelView} from './modelPosition';
import ModelHierarchy from './ModelHierarchy';
import GalleryExport from './GalleryExport';
import './projectSettings.css';

type Props={save:(state:State)=>Promise<void>;snap:Snapshot;view:ModelView;filtered?:Row[];usage:boolean;users:Map<string,Row[]>;country:string};
const noop=()=>{};
export default function ProjectSettings({save,snap,view,filtered,usage,users,country}:Props){
 const [mode,setMode]=useState(view);
 const [current,setCurrent]=useState(!!filtered);
 const all=useMemo(()=>{
   const deleted=new Set(snap.state.families.filter(f=>f.deleted).map(f=>f.family_uid));
   return snap.state.models.filter(m=>!m.deleted&&!deleted.has(m.family_uid))
     .sort((a,b)=>(snap.numbers[a.model_uid]||'').localeCompare(snap.numbers[b.model_uid]||''));
 },[snap]);
 // Reuse the manager's III groups, ordering, marks and recipient overrides.
 return <>
  <div className="pagehead"><div><Text size={700} weight="semibold">{t('项目设置')}</Text>
    <p>{snap.state.project.name}</p></div><div className="actions"><ModPicker state={snap.state} save={save}/></div></div>
  <ModelHierarchy grid snap={snap} models={current&&filtered?filtered:all} view={mode} usage={current&&usage}
   country={current?country:'all'} users={users} major="all" search="" selected={null}
   onSelect={noop} onEdit={noop} onAdd={noop} onFamilyEdit={noop} onFamilyDelete={noop}
   renderGallery={data=><GalleryExport data={data} view={mode} changeView={setMode} current={current}
     filterAvailable={!!filtered} changeScope={setCurrent}/>}/>
 </>;
}
