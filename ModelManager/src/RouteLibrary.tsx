import {chain,projectRecords} from './TechnologyLinks';
import {projectSearch} from './SpecialProjectMark';
import {useProjectId} from './api';
import {t} from './i18n';
import MiddleEditor from './MiddleEditor';
import {useEffect,useState} from 'react';
import {createPortal} from 'react-dom';
import {catalogue} from './catalog';
import {hostBadge} from './hostCatalog';
import {gamePositionName, gamePositions} from './gamePositions';
import PositionHeader from './PositionHeader';
import PositionTree from './PositionTree';
import {positionCatalogue} from './positionCatalog';
import {type State,type Row} from './api';
export default function RouteLibrary({host,state,onEdit,onCreate,onAddLink,filter,onSave,onOpenMiddle }:{onOpenMiddle:()=>void;host?:React.ReactNode;state:State;onEdit:(r:Row)=>void;onCreate:()=>void;onAddLink:()=>void;filter:string;onSave:(s:State)=>Promise<void>}){
 const projectId=useProjectId();
 const [editing,setEditing]=useState<{major:string;mid:Row}|null>(null);
 const[search,setSearch]=useState(''),[selected,setSelected]=useState<string>();
 const editorHost=document.getElementById('position-editor-host-'+projectId);
 useEffect(()=>{setEditing(null);setSelected(undefined);},[filter]);
 const builtIn=new Set(catalogue({model_import:state.project.model_import}).flatMap(c=>c.children.map((mid:Row)=>c.code+'/'+mid.key)));
 const categories=positionCatalogue(state,'game').map(c=>({...c,children:c.children.map((mid:Row)=>({...mid,readOnly:builtIn.has(c.code+'/'+mid.key)}))}));
 const rows=gamePositions(state).map(r=>{const special=projectRecords(chain(state,r));const model=state.models.find(m=>m.route_uid===r.route_uid),f=state.families.find(f=>f.family_uid===model?.family_uid);return {special,badge:hostBadge(state.project,r),id:r.route_uid,major:r.major_class||f?.major_class,middle:r.subrange||f?.subrange,label:`${r.code||r.archetype||t("待指定代码")} ${gamePositionName(r)}`,searchText:[r.archetype,r.sprite,projectSearch(special),...r.reality_roles].join(' '),locked:!!(r.official_catalog_key||r.definition_verified),description:r.archetype||t("待核实链路"),record:{...r,major_class:r.major_class||f?.major_class,subrange:r.subrange||f?.subrange}};});
 return <><PositionHeader host={host} onAddLink={()=>{setEditing(null);onAddLink();}} title={t("游戏定位与链路")} description={t("点击条目，在右侧查看或编辑链路。")} search={search} onSearch={setSearch} onAdd={()=>{setEditing(null);onCreate();}}><PositionTree onEditMiddle={(major,mid)=>{onOpenMiddle();setSelected(undefined);setEditing({major,mid});}} categories={categories} rows={rows} filter={filter} search={search} selected={selected} onSelect={r=>{setEditing(null);setSelected(r.id);onEdit(r.record);}}/></PositionHeader>{editorHost&&editing&&createPortal(<MiddleEditor key={editing.major+editing.mid.key} state={state} mode="game" major={editing.major} mid={editing.mid} onSave={onSave} onClose={()=>setEditing(null)}/>,editorHost)}</>;
}
