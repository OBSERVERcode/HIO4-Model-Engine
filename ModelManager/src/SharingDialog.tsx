import LoadingRing from './LoadingRing';
import {t as uiText} from './i18n';
import {CountryIdentity} from './CountryLanguage';
import {useEffect,useState} from 'react';
import {Button,Dialog,DialogActions,DialogBody,DialogContent,DialogSurface,DialogTitle} from '@fluentui/react-components';
import {useProjectBridge,type Row,type State} from './api';
import {countryInfo} from './countries';
import {filters,fields,labels,scopes,split,ideologyLabel,type Axis} from './sharingFilters';
type Picks=Record<Axis,string[]>;
const uniq=(values:string[])=>[...new Set(values)];
type Group={name:string;tags:string[]};
type Groups=Record<string,Group>;
type Props={state:State;year?:number;home:string;groupData:Groups;tags:string[];rows:Row[];defaults:Row;close:()=>void;apply:(countries:string[],settings:Row,rules:Row[],groups:Groups)=>void};

export function SharingDialog({state,year,home,groupData,tags,rows,defaults,close,apply}:Props){
 const bridge=useProjectBridge();
 const [options,load]=useState<Row>({});
 const [error,fail]=useState('');
 const [axis,tab]=useState<Axis>('countries');
 const [query,search]=useState('');
 // A scope inferred from ideology must disappear with its last filter.
 const [worldMode,setWorldMode]=useState<'none'|'manual'|'ideology'>('none');
 const [pool,asPool]=useState(false);
 const [limit,trigger]=useState('');
 const [mode,change]=useState(defaults.mode||'managed');
 const [p,set]=useState<Picks>({countries:[],groups:[],exclude:[],continents:[],ideologies:[],cultures:[],sub_units:split(defaults.sub_units),dlcs:[]});
 useEffect(()=>{
   let live=true;
   bridge<Row>('sharing_options',{revision:state.project.revision}).then(result=>{if(live)load(result)}).catch(e=>{if(live)fail(String(e))});
   return ()=>{live=false};
 },[bridge,state.project.revision]);
 const [draft,storeGroups]=useState(groupData);
 const [editing,edit]=useState<(Group&{id:string})|null>(null);
 const groups:Record<string,string[]>={...options.groups};
 for(const [id,g] of Object.entries(draft))groups[id]=g.tags;
 const countries=uniq([...tags,...(options.countries||[]),...rows.map(d=>d.game_tag),...Object.values(groups).flat()])
   .filter(t=>t!=='GEN'&&/^[A-Z][A-Z0-9]{2}$/.test(t)).sort();
 const name=editing?.name.trim()||'';
 const duplicate=!!editing&&Object.keys(groups).some(id=>id!==editing.id&&(draft[id]?.name||id).toLowerCase()===name.toLowerCase());
 const validGroup=!!name&&!duplicate&&!!editing?.tags.length;
 function finishGroup(only:boolean){
   if(!editing||!name||duplicate||!editing.tags.length)return;
   const id=editing.id||'grp_'+crypto.randomUUID().replaceAll('-','');
   const updated={...draft,[id]:{name,tags:editing.tags}};
   if(only){apply([],{},[],updated);return}
   storeGroups(updated);
   const chosen=uniq([...p.groups,id]);
   const available=[...p.countries,...chosen.flatMap(g=>g===id?editing.tags:groups[g])];
   set({...p,groups:chosen,continents:[],exclude:p.exclude.filter(t=>available.includes(t))});
   setWorldMode('none');edit(null);search('');
 }
 const existing=[home,...rows.map(d=>d.game_tag)];
 const explicit=uniq([...p.countries,...p.groups.flatMap(g=>groups[g]||[])]);
 const targets=explicit.filter(t=>!p.exclude.includes(t));
 const global=worldMode==='manual';
 const byIdeology=worldMode==='ideology'&&p.ideologies.length>0;
 const dynamic=global||byIdeology||p.continents.length>0;
 const values:string[]=editing||axis==='countries'?countries
   :axis==='groups'?Object.keys(groups):axis==='exclude'?explicit
   :axis==='continents'?Object.keys(scopes).filter(k=>!['countries','default'].includes(k))
   :uniq([...(options[axis]||[]),...p[axis]]);
 function toggle(key:string){
   const next={...p,[axis]:p[axis].includes(key)?p[axis].filter(t=>t!==key):[...p[axis],key]};
   if(axis==='ideologies'&&!p.ideologies.length&&!dynamic&&!p.countries.length&&!p.groups.length){
     setWorldMode('ideology');
   }
   if(axis==='continents'){setWorldMode('none');next.countries=[];next.groups=[];next.exclude=[]}
   if(axis==='countries'||axis==='groups'){
     setWorldMode('none');next.continents=[];
     const available=[...next.countries,...next.groups.flatMap(g=>groups[g]||[])];
     next.exclude=next.exclude.filter(t=>available.includes(t));
   }
   set(next);
 }
 function choose(k:Axis){tab(k);search('')}
 function add(){
   const settings:Row={...defaults,mode,enabled:true};
   for(const k of ['ideologies','cultures','sub_units'] as const)settings[k]=p[k].join(' ');
   settings.limit=[...p.dlcs.map(d=>'has_dlc = "'+d+'"'),limit.trim()].filter(Boolean).join('\n');
   const rules:Row[]=[];
   // Unrestricted geography with a required ideology predicate, never a GEN deployment.
   for(const scope of global||byIdeology?['default']:p.continents)rules.push({...settings,id:crypto.randomUUID(),scope});
   if(p.groups.length||(!dynamic&&pool))rules.push({...settings,id:crypto.randomUUID(),scope:'countries',groups:p.groups.join(' '),countries:p.countries.join(' '),exclude:p.exclude.join(' ')});
   apply(rules.length?[]:targets,settings,rules,draft);
 }
 const country=!!editing||axis==='countries'||axis==='exclude';
 const list=values.filter(key=>editing||axis!=='countries'||pool||key!==home).map(key=>{
   const info=country?countryInfo(key,state.project):null;
   const label=!editing&&axis==='groups'?draft[key]?.name:info?.short_zh||labels[key]||(axis==='continents'?scopes[key]:'');
   return {key,info,label:axis==='groups'?label:uiText(label||'')};
 }).filter(({key,info,label})=>[key,label,info?.zh,info?.en,axis==='groups'&&!editing?groups[key]?.join(' '):''].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 const canAdd=!!options.groups&&!error&&(dynamic||targets.length>0);
 return <Dialog open onOpenChange={(_,v)=>{if(!v.open){if(editing){edit(null);search('')}else close()}}}>
  <DialogSurface className="dialog-long sharing-dialog" data-sharing-dialog>
   <DialogBody>
    <DialogTitle>{editing?(editing.id?uiText("编辑国家组"):uiText("新增国家组")):uiText("添加使用国家")}</DialogTitle>
    <DialogContent>
     {editing?<div className="group-editor">
       <label>{uiText("国家组名称")}<input autoFocus data-group-name maxLength={60} value={editing.name} placeholder={uiText("例如 北美盟友")} onChange={e=>edit({...editing,name:e.target.value})}/></label>
       {duplicate&&<small role="alert">{uiText("已有同名国家组，请换一个名称。")}</small>}
       <div className="sharing-target"><strong>{uiText("已选")} {editing.tags.length} {uiText("国")}</strong><span>{editing.tags.join(' · ')||uiText("请勾选至少一个国家")}</span>
        <Button size="small" disabled={!editing.tags.length} onClick={()=>edit({...editing,tags:[]})}>{uiText("清空选择")}</Button></div>
       <div className="sharing-search"><input type="search" aria-label={uiText("搜索组内国家")} placeholder={uiText("搜索国家名称或代码")} value={query} onChange={e=>search(e.target.value)}/></div>
       <p className="sharing-tip">{uiText("“仅更新国家组”不新增分配。保存型号后，本项目内引用该组的型号都会使用这份名单。")}</p>
     </div>:<>
     <div className="sharing-target">
      <strong>{uiText("接收范围")}</strong>
      <button type="button" data-world aria-pressed={global} onClick={()=>{setWorldMode(global?(p.ideologies.length?'ideology':'none'):'manual');set({...p,countries:[],groups:[],exclude:[],continents:[]})}}>{uiText("全球 · default")}</button>
      <span aria-live="polite">{byIdeology?ideologyLabel(p.ideologies):global?uiText("全球"):p.continents.length?p.continents.map(k=>uiText(scopes[k])).join('、'):targets.length?targets.join('、') :uiText('请选择国家、国家组、大洲或全球')}</span>
     </div>
     <div className="sharing-axes">{fields.map(k=><button type="button" key={k} data-axis={k} aria-pressed={axis===k} onClick={()=>choose(k)}>{uiText(filters[k])}{p[k].length>0&&<b>{p[k].length}</b>}</button>)}</div>
     <div className="sharing-search"><input type="search" aria-label={uiText("搜索共享条件")} value={query} placeholder={uiText("搜索")+' '+uiText(filters[axis])+' '+uiText("或英文代码")} onChange={e=>search(e.target.value)}/>
     {axis==='groups'&&<Button size="small" appearance="primary" data-new-group disabled={!options.groups} onClick={()=>{search('');edit({id:'',name:'',tags:[]})}}>{uiText("＋ 新增国家组")}</Button>}
     <Button size="small" disabled={!p[axis].length} onClick={()=>set({...p,[axis]:[],...(['countries','groups'].includes(axis)?{exclude:[]}: {})})}>{uiText("清空本项")}</Button></div>
     <p className="sharing-tip">{axis==='ideologies'?uiText("只勾选意识形态时，仅向匹配的国家共享，来源国不变。另选国家、国家组或大洲可缩小范围。"):axis==='groups'?uiText("可多选，与单独勾选的国家合并。点击“添加”后保存型号，其他型号即可复用。"):axis==='exclude'?uiText("只从本次国家与组的名单中扣除，保留原有部署。"):axis==='dlcs'?uiText("勾选的 DLC 必须同时启用，可再填写原生触发器。"):axis==='countries'?uiText("已有部署保留。选国家或国家组会替换本次的大洲、全球范围。"):axis==='continents'?uiText('可勾选多个大洲，将替换本次的国家、国家组或全球范围。'):uiText('同项内满足任一项即可，不同项须同时满足。留空不限。')}</p>
     {error&&<p role="alert">{error}</p>}
     {axis==='countries'&&<label className="sharing-pool"><input type="checkbox" data-pool checked={pool} onChange={e=>{
       asPool(e.target.checked);
       if(!e.target.checked)set({...p,countries:p.countries.filter(t=>!existing.includes(t)),exclude:[]});
     }}/> {uiText("作为独立范围追加，允许同一国家使用多个条件池")}</label>}
     {axis==='dlcs'&&<label className="sharing-limit">{uiText("附加 limit 触发器")}<textarea rows={3} value={limit} placeholder={uiText("仅填写 limit 大括号内的内容")} onChange={e=>trigger(e.target.value)}/></label>}
     </>}
     <div className="sharing-checks" key={editing?'members':axis}>
      {list.map(({key,label,info})=>{
       if(editing)return <label key={key}>
         <input type="checkbox" data-group-tag={key} checked={editing.tags.includes(key)} onChange={e=>edit({...editing,tags:e.target.checked?[...editing.tags,key]:editing.tags.filter(t=>t!==key)})}/>
         <CountryIdentity tag={key} project={state.project} year={year}/>
       </label>;
       if(axis==='groups')return <div key={key} className="sharing-group">
         <label><input type="checkbox" data-option={key} checked={p.groups.includes(key)} onChange={()=>toggle(key)}/>
          <span>{label||key}<small>{groups[key].join(' · ')}</small></span></label>
         {draft[key]&&<Button size="small" data-edit-group={key} onClick={()=>{search('');edit({...draft[key],id:key})}}>{uiText("编辑")}</Button>}
       </div>;
       const taken=axis==='countries'&&!pool&&existing.includes(key);
       return <label key={key} className={taken?'taken':''}>
        <input type="checkbox" data-option={key} checked={taken||p[axis].includes(key)} disabled={taken} onChange={()=>toggle(key)}/>
        {info?<CountryIdentity tag={key} project={state.project} year={year}/>:
          <span>{label||key}{label&&<small>{key}</small>}</span>}
        {taken&&<small>{uiText("已有")}</small>}
       </label>
      })}
     </div>
     {!list.length&&<p>{!options.groups?error?null:<><LoadingRing/> {uiText("正在读取宿主定义…")}</>:axis==='exclude'?uiText("请先选择国家或国家组"):editing?uiText("没有匹配的国家"):axis==='groups'?uiText("没有匹配的国家组"):uiText("没有匹配的选项")}</p>}
    </DialogContent>
    <DialogActions>
     {editing?<><Button data-cancel-group onClick={()=>{edit(null);search('')}}>{uiText("取消")}</Button>
      <Button data-only-group disabled={!validGroup} onClick={()=>finishGroup(true)}>{uiText("仅更新国家组")}</Button>
      <Button appearance="primary" data-finish-group disabled={!validGroup} onClick={()=>finishGroup(false)}>{uiText("完成并选中")}</Button></>:<>
     <select aria-label={uiText("分配方式")} value={mode} onChange={e=>change(e.target.value)}>
      <option value="managed">{uiText("插件联动")}</option><option value="native">{uiText("原生模型与图标")}</option>
      <option value="models">{uiText("原生仅模型")}</option><option value="icons">{uiText("原生仅图标")}</option>
     </select>
     <Button onClick={close}>{uiText("取消")}</Button>
     <Button appearance="primary" data-confirm-share disabled={!canAdd} onClick={add}>{uiText("添加")}{canAdd?' · '+(byIdeology?uiText("按意识形态"):global?uiText("全球"):dynamic?p.continents.length+uiText("个大洲"):targets.length+uiText("国")):''}</Button>
     </>}
    </DialogActions>
   </DialogBody>
  </DialogSurface>
 </Dialog>
}
