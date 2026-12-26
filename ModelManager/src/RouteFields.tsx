import LoadingRing from './LoadingRing';
import {t} from './i18n';
import RouteContractFields from './RouteContractFields';
import LevelLabel from './LevelLabel';
import {useNoticeState} from './Notices';
import {majorsFor,middleFor} from './catalog';
import RealityPicker from './RealityPicker';
import { realityRoles } from './realityRoles';
import Select from './SearchSelect';
import { Button, Field, Input, Text } from '@fluentui/react-components';
import { useState } from 'react';
import { useProjectBridge, type Row } from './api';
import { majors,middle,smallTypes } from './classification';
export default function RouteFields({row,onChange,project}:{project:Row;row:Row;onChange:(patch:Row)=>void}){
 const bridge=useProjectBridge();
 const locked=!!row.official_catalog_key;
 const majors=majorsFor(project),middle=middleFor(project);
 const [catalog,setCatalog]=useState<Row[]>([]),[error,setError]=useNoticeState('error');
 const [pending,setPending]=useState<'scan'|'resolve'>();
 async function read(action:'scan'|'resolve'){
  setPending(action);setError('');
  try{
   if(action==='scan')setCatalog((await bridge('scan')).rows);
   else{
    const result=await bridge('load');
    onChange(await bridge('route_resolve',{route:row,revision:result.state.project.revision}));
   }
  }catch(e){setError(String(e));}finally{setPending(undefined);}
 }
 return <>
 <Button disabled={locked||!!pending} onClick={()=>void read('scan')}>{pending==='scan'&&<LoadingRing/>}{t("读取游戏与已登记 Mod 的装备定义")}</Button>{error&&<Text>{error}</Text>}
 {catalog.length>0&&<Field label={t("游戏定义")}><Select disabled={locked} value={row.game_definition||''} onChange={e=>{const entry=catalog.find(r=>r.name===e.target.value);if(!entry)return;onChange({game_definition:entry.name,archetype:entry.fields.archetype||entry.name,parent:entry.fields.parent||entry.name,sprite:entry.fields.sprite||'',definition_source:entry.source});}}><option value="">{t("选择定义")}</option>{catalog.map((r,i)=><option key={i} value={r.name}>{r.name}</option>)}</Select></Field>}
 <Field label={<LevelLabel name={t("装备装备类别")} level="I"/>}><Select disabled={locked} value={row.major_class||''} onChange={e=>onChange({major_class:e.target.value,subrange:middle[e.target.value]?.[0]?.[0]||''})}><option value="">{t("未映射")}</option>{Object.entries(majors).map(([k,v])=><option key={k} value={k}>{k} {v}</option>)}</Select></Field>
 {row.major_class&&<Field label={<LevelLabel name={t("装备装备系列")} level="II"/>}><Select disabled={locked} value={row.subrange||''} onChange={e=>onChange({subrange:e.target.value})}>{middle[row.major_class]?.map(([sub,code,name])=><option key={sub} value={sub}>{code} {name}</option>)}</Select></Field>}
 <Button disabled={!!pending} onClick={()=>void read('resolve')}>{pending==='resolve'&&<LoadingRing/>}{t("按两种标准方式补全链路")}</Button>
 {row.configuration_note&&<Text size={200}>{row.configuration_note}</Text>}

 <RouteContractFields row={row} onChange={onChange}/>
 </>;
}
