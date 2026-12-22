import {t} from './i18n';
import {Assembly} from './SourceComponents';
import RegistrationDetails from './RegistrationDetails';
import {classificationLabel,needsReview,tentative,reviewed} from './classificationReview';
import RoleReview from './RoleReview';
import LevelLabel from './LevelLabel';
import {displayCode} from './displayCodes';
import CodeName from './CodeName';
import {hostId,modelRoutes} from './hostCatalog';
import {gamePositions,gamePositionName} from './gamePositions';
import {useState} from 'react';
import {Button,Field,Text,Combobox,Option,Switch} from '@fluentui/react-components';
import Select,{selectPositioning} from './SearchSelect';
import {positionCatalogue} from './positionCatalog';
import {realityRoleLabel, realityRolesFor} from './realityRoles';
import type {State,Row} from './api';

export default function FamilyRoutes({row,state,onChange,defaultGame=false}:{defaultGame?:boolean;row:Row;state:State;onChange:(patch:Row)=>void}){
 const[query,setQuery]=useState<string|null>(null),[open,setOpen]=useState(false);
 const[showGame,setShowGame]=useState(defaultGame);
 const roles:Row[]=realityRolesFor(state),routes=gamePositions(state);
 const candidates=roles.filter(r=>row.reality_candidates?.includes(r.id));
 const record=row.classification_record;
 const eligible=roles;
 const active=roles.find(r=>r.id===row.reality_role);
 const major=active?.major||row.reality_major||'',group=active?.group||row.reality_group||'';
 const categories=positionCatalogue(state,'reality').filter(c=>eligible.some(r=>(r.major||'CUSTOM')===c.code));
 const parent=categories.find(c=>c.code===major),groups=(parent?.children||[]).filter((m:Row)=>eligible.some(r=>r.major===major&&(r.group||'自定义')===m.key));
 const options=eligible.filter(r=>query!==null&&query.trim()?`${displayCode(r.code||r.id.toUpperCase())} ${r.code} ${r.name} ${r.en} ${r.group}`.toLowerCase().includes(query.toLowerCase()):(!major||r.major===major)&&(!group||r.group===group));
 const classifications=positionCatalogue(state,'game');
 const gamePath=(r:Row)=>{const c=classifications.find(c=>c.code===r.major_class),m=c?.children.find((m:Row)=>m.key===r.subrange);return [c?`${c.code} ${t(c.name)}`:r.major_class,m?`${m.code} ${t(m.name)}`:r.subrange,`${r.code||r.archetype||''} ${gamePositionName(r)}`].filter(Boolean).join(' / ');};
 const label=(r:Row)=>`${displayCode(r.code||r.id.toUpperCase())} ${realityRoleLabel(r)}`;
 const activeIds=active?[active.id,...(row.additional_roles||[])]:[];
 const pinned=modelRoutes(state,row,active?.id,routes);
 const registrations=row.registration_links?.[hostId(state.project)];
 const defaults=routes.filter(r=>activeIds.some(id=>r.reality_roles.includes(id))||
    (registrations?.role===active?.id&&registrations?.extra?.includes(r.archetype)));
 const mappedRoutes=pinned??defaults;
 const selected:string[]=active?mappedRoutes.map(r=>r.route_uid):(row.route_uids||(row.route_uid?[row.route_uid]:[]));
 function resetLink(){
   const links={...row.model_route_links};
   delete links[hostId(state.project)];
   onChange({model_route_links:links,route_uids:defaults.map(r=>r.route_uid),route_uid:defaults[0]?.route_uid||'',host_unmapped:!defaults.length});
 }
 function match(id:string,origin='manual'){
   const role=roles.find(r=>r.id===id)!;
   const matches=modelRoutes(state,row,id,routes)??routes.filter(r=>(r.reality_roles||[r.reality_role]).includes(id));
   const mapped=matches.find(r=>r.route_uid===row.route_uid)||matches[0];
   onChange({role_origin:origin,additional_roles:(row.additional_roles||[]).filter((other:string)=>other!==id),reality_role:id,reality_major:role.major,reality_group:role.group,route_uids:matches.map(r=>r.route_uid),route_uid:mapped?.route_uid||'',routes_unlocked:false,mapping_disabled:false,host_unmapped:!mapped,major_class:role.major,subrange:role.subrange||role.group});
   setQuery(null);
 }
 return <div className="asset-fields">
  <div className="position-display-toggles"><Text weight={!showGame?'semibold':'regular'}>{t("现实定位")}</Text><Switch aria-label={t("切换现实定位和游戏定位")} checked={showGame} onChange={(_,d)=>setShowGame(d.checked)}/><Text weight={showGame?'semibold':'regular'}>{t("游戏定位")}</Text></div>
  <Assembly state={state} row={row}/>
  <RegistrationDetails state={state} row={row}/>
  {pinned&&<div>{t('沿用当前宿主的原装备入口')}{row.model_uid&&<Button size="small" onClick={resetLink}>{t('恢复定位默认映射')}</Button>}</div>}
  {row.reference_game_positions?.length>0&&<Text size={200}>{t('原始游戏定位')} · {row.reference_game_positions.join(' / ')}</Text>}
  {record&&<div className="asset-fields">
   <Text weight="semibold">{t(classificationLabel(row))}{tentative(row)&&record.conflicts?' · '+t('暂定分类'):''}</Text>
   {record.knowledge&&<details>
    <summary>{t('现实型号知识库')} · {record.knowledge.designation}</summary>
    <div>{t('扫描原判')} · {record.knowledge.previous||t('未分类')} → {record.knowledge.role}</div>
    <div>{record.knowledge.reason}</div>
    {record.knowledge.reference&&<div style={{overflowWrap:'anywhere'}}>{record.knowledge.reference}</div>}
    <small style={{overflowWrap:'anywhere'}}>{record.knowledge.id}</small>
   </details>}
   {!record.knowledge&&record.suggested&&<Text size={200}>{t('扫描原判')} · {record.suggested} · {t('来源宿主反查')} · {record.source_host} {record.source_keys?.join(' / ')}</Text>}
   {record.designations?.length>0&&<Text size={200}>{t('型号族')} · {record.designations.join(' / ')}</Text>}
   {Object.entries(record.anchors||{}).map(([id,names])=><Text size={200} key={id}>{id} · {(names as string[]).join(' / ')}</Text>)}
   {active&&needsReview(row)&&!reviewed(row)&&<Button size="small" onClick={()=>onChange({role_origin:'manual'})}>{t('确认当前现实定位')}</Button>}
  </div>}
  {row.role_origin==='local'&&<Text size={200}>{t('本地映射建议，可修改')}</Text>}
  {row.source_inventory&&<RoleReview key={row.model_uid} roles={eligible} onSelect={id=>match(id,'ai_review')}/>}
  {(!active||needsReview(row))&&candidates.length>0&&<div className="mapped-position-list"><strong>{t('来自原登记的候选，请确认现实定位')}</strong>
    {candidates.map(r=><Button key={r.id} size="small" onClick={()=>match(r.id)}>{realityRoleLabel(r)}</Button>)}</div>}
  {!showGame&&<div className="asset-fields"><Text weight="semibold">{t("现实定位")}</Text><Field label={<LevelLabel name={t("现实装备类别")} level="I"/>}><Select value={major} onChange={e=>onChange({reality_major:e.target.value,reality_group:'',reality_role:'',route_uids:[],route_uid:''})}><option value="">{t("选择现实装备类别")}</option>{categories.map(c=><option key={c.code} value={c.code}>{c.code} {t(c.name)}</option>)}</Select></Field><Field label={<LevelLabel name={t("现实装备系列")} level="II"/>}><Select value={group} onChange={e=>onChange({reality_group:e.target.value,reality_role:'',route_uids:[],route_uid:''})}><option value="">{t("选择现实装备系列")}</option>{groups.map((g:Row)=><option key={g.key} value={g.key}>{g.code} {t(g.name)}</option>)}</Select></Field><Field label={<LevelLabel name={t("具体定位")} level="III"/>}><Combobox open={open} positioning={selectPositioning} listbox={{style:{maxHeight:320,overflowY:'auto'}}} placeholder={t("输入缩写或全名，可搜索全部分类")} value={query??(active?label(active):'')} selectedOptions={active?[active.id]:[]} onChange={e=>{setQuery(e.target.value);setOpen(true);}} onOpenChange={(_,d)=>{setOpen(d.open);if(!d.open)setQuery(null);}} onOptionSelect={(_,d)=>{if(d.optionValue){match(d.optionValue);setOpen(false);}}}>{options.map(r=><Option key={r.id} value={r.id} text={label(r)}><CodeName text={label(r)}/></Option>)}</Combobox></Field></div>}
  {!showGame&&active&&row.additional_roles?.length>0&&<div className="mapped-position-list">
   <Text weight="semibold">{t('保留的其他定位')}</Text>
   {roles.filter(r=>row.additional_roles.includes(r.id)).map(r=><div key={r.id}>{realityRoleLabel(r)} <Button size="small" appearance="subtle"
     onClick={()=>onChange({additional_roles:row.additional_roles.filter((id:string)=>id!==r.id)})}>{t('移除')}</Button></div>)}
  </div>}
  {!showGame&&active&&<div className="mapped-position-list"><Text weight="semibold">{t("对应游戏定位")}</Text>{mappedRoutes.length?mappedRoutes.map(r=><Text key={r.route_uid} size={200}>{gamePath(r)}{r.route_uid===row.route_uid?t(" · 当前使用"):''}</Text>):<Text size={200}>{t("此现实定位尚未建立游戏链路。")}</Text>}</div>}
  {showGame&&<GameRouteFields
    key={[hostId(state.project),row.model_uid||row.family_uid,row.reality_role,row.route_uid].join('/')}
    categories={classifications} routes={active?mappedRoutes:routes} path={gamePath}
    row={row} onChange={onChange}
    linked={routes.filter(r=>selected.includes(r.route_uid)).map(gamePath)}
  />}
 </div>;
}

// Browsing the upper levels never changes a saved assignment or its numbering.
function GameRouteFields({categories,routes,path,row,onChange,linked}:{
 categories:Row[];routes:Row[];path:(r:Row)=>string;row:Row;onChange:(patch:Row)=>void;linked:string[];
}){
 const current=routes.find(r=>r.route_uid===row.route_uid);
 const majorOf=(r:Row)=>r.major_class||'X';
 const seriesOf=(r:Row)=>r.subrange||'pending';
 const [major,setMajor]=useState<string>(current?majorOf(current):'');
 const [series,setSeries]=useState<string>(current?seriesOf(current):'');
 const groups=categories.filter(c=>routes.some(r=>majorOf(r)===c.code))
   .map(c=>({...c,children:c.children.filter((m:Row)=>routes.some(r=>majorOf(r)===c.code&&seriesOf(r)===m.key))})) as Row[];
 // Retain valid custom/legacy routes even if the project has no category label for them.
 for(const route of routes){
   const code=majorOf(route),key=seriesOf(route);
   let group=groups.find(c=>c.code===code);
   if(!group){group={code,name:code==='X'?'未分类':'',children:[]};groups.push(group);}
   if(!group.children.some((m:Row)=>m.key===key))group.children.push({key,code:'',name:key==='pending'?'未分类':key});
 }
 const children:Row[]=groups.find(c=>c.code===major)?.children||[];
 const filtered=routes.filter(r=>(!major||majorOf(r)===major)&&(!series||seriesOf(r)===series));
 const chosen=current&&filtered.includes(current)?current.route_uid:'';
 const category=current&&groups.find(c=>c.code===majorOf(current));
 const middle=category?.children.find((m:Row)=>m.key===seriesOf(current!));
 const placement=category&&middle?[category.code,[middle.code,t(middle.name)].filter(Boolean).join(' ')].join(' / '):t('未分类');
 function choose(uid:string){
   const route=filtered.find(r=>r.route_uid===uid);
   if(route){setMajor(majorOf(route));setSeries(seriesOf(route));}
   onChange({routes_unlocked:true,mapping_disabled:false,route_uid:uid,route_uids:route?[uid]:[],
     ...(!row.reality_role&&route?.major_class&&route?.subrange?{major_class:route.major_class,subrange:route.subrange}:{})});
 }
 return <div className="asset-fields" data-game-levels>
   <Text weight="semibold">{t("游戏定位")}</Text>
   <Field label={<LevelLabel name={t("游戏装备类别")} level="I"/>}>
    <Select value={major} onChange={e=>{setMajor(e.target.value);setSeries('');}}>
     <option value="">{t("选择游戏装备类别")}</option>
     {groups.map(c=><option key={c.code} value={c.code}>{c.code} {t(c.name)}</option>)}
    </Select>
   </Field>
   <Field label={<LevelLabel name={t("游戏装备系列")} level="II"/>}>
    <Select key={major} value={series} disabled={!major} onChange={e=>setSeries(e.target.value)}>
     <option value="">{t("选择游戏装备系列")}</option>
     {children.map(m=><option key={m.key} value={m.key}>{m.code} {t(m.name)}</option>)}
    </Select>
   </Field>
   <Field label={<LevelLabel name={t("具体游戏定位")} level="III"/>}>
    <Select key={major+'/'+series} value={chosen} onChange={e=>choose(e.target.value)}>
     <option value="">{t("选择游戏定位")}</option>
     {filtered.map(r=><option key={r.route_uid} value={r.route_uid}>{series?
       [r.code||r.archetype,gamePositionName(r)].filter(Boolean).join(' '):path(r)}</option>)}
    </Select>
   </Field>
   <Text size={200}>{linked.length?t("已关联：{0}",linked.join('、')):t("尚未关联游戏定位。")}</Text>
   <Text size={200}>{t("列表分类：")}{placement}</Text>
 </div>;
}
