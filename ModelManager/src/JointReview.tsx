import {useState,useEffect} from 'react';
import {Button,Input,Select,Spinner} from '@fluentui/react-components';
import {useUiLanguage} from './i18n';
import {useProjectBridge,useProjectId,type Row} from './api';
import {useSpace} from './ProjectTabs';

export function JointReview({project,locked,busy}:{project:Row;locked:boolean;busy:(value:boolean)=>void}){
 const en=useUiLanguage()==='en',bridge=useProjectBridge(),id=useProjectId();
 const {modified,tabs}=useSpace();
 const [items,list]=useState<Row[]>([]),[keys,order]=useState(['@']);
 const [error,fail]=useState(''),[running,run]=useState(false),[result,show]=useState<Row>();
 const [query,search]=useState(''),[kind,filter]=useState(''),[focus,choose]=useState('');
 const source=(k:string)=>k==='@'?{...project,local_id:id}:items.find(r=>r.key===k)!;
 const dirty=(r:Row)=>modified.includes(r.local_id)||tabs.fresh.includes(r.local_id);
 const blocked=keys.some(k=>dirty(source(k)));
 const host=project.model_import?.host_kind||'vanilla';
 const peers=items.filter(r=>r.host===host&&!keys.includes(r.key));
 useEffect(()=>{if(blocked)show(undefined)},[blocked]);
 function change(next:string[]){order(next);show(undefined);fail('')}
 async function request(load=false){
  show(undefined);fail('');run(true);busy(true);
  try{
   const res=await bridge<Row>('joint_export',{revision:project.revision,keys,list:load});
   if(load){list(res.items);order(prev=>prev.filter(k=>k==='@'||res.items.some((r:Row)=>r.key===k)));
    if(!res.items.some((r:Row)=>r.host===host))fail(en?'No other saved project for this host.':'没有其他使用同一宿主的已保存项目。');
   }else{show(res);choose('');search('');filter(res.changed?'changed':'')}
  }catch(e){fail(e instanceof Error?e.message:String(e))}
  finally{run(false);busy(false)}
 }
 return <section className="settings-block export-effects joint-review" data-joint data-project-busy={running}>
  <header><strong>{en?'Multi-work review':'多作品联合检查'}</strong>
   <Button data-joint-list disabled={locked} onClick={()=>void request(true)}>{en?'Refresh projects':'刷新项目列表'}</Button>
   {running&&<Spinner size="tiny"/>}
  </header>
  <div className="setting-body">
   <small>{en?'Saved projects on the same host, first to last. Temporary exports only. No playset changes.':'从上到下依次加载同一宿主的已保存项目。只在临时目录导出，不修改播放集。'}</small>
   {keys.map((key,i)=><div key={key} className="preset-row">
    <span>{i+1}　{source(key).name} · r{source(key).revision}{key==='@'?(en?' (current)':'（当前）'):''}</span>
    <Button size="small" disabled={locked||!i} aria-label={en?'Move up':'上移'} onClick={()=>{const next=[...keys];next.splice(i,1);next.splice(i-1,0,key);change(next)}}>↑</Button>
    <Button size="small" disabled={locked||i===keys.length-1} aria-label={en?'Move down':'下移'} onClick={()=>{const next=[...keys];next.splice(i,1);next.splice(i+1,0,key);change(next)}}>↓</Button>
    {key!=='@'&&<Button size="small" disabled={locked} onClick={()=>change(keys.filter(k=>k!==key))}>{en?'Remove':'移出检查'}</Button>}
   </div>)}
   <div className="preset-row">
    <Select data-joint-add disabled={locked||!peers.length} aria-label={en?'Add project':'添加项目'} value="" onChange={(_,d)=>change([...keys,d.value])}>
     <option value="" disabled>{items.length?(en?'Add project':'添加项目'):(en?'Refresh to list projects':'请先刷新项目列表')}</option>
     {peers.map(r=><option key={r.key} disabled={dirty(r)} value={r.key}>{r.name} · r{r.revision} · {r.file}{dirty(r)?(en?' (save first)':'（请先保存）'):''}</option>)}
    </Select>
    <Button data-joint-run appearance="primary" disabled={locked||blocked||keys.length<2} onClick={()=>void request()}>{en?'Check both orders':'检查正序与倒序'}</Button>
    {blocked&&<small>{en?'Save all selected projects first.':'请先保存参与检查的项目。'}</small>}
   </div>
   {running&&<small role="status">{en?'Reading projects and checking resources…':'正在读取项目并核对资源，完整检查可能需要几分钟。'}</small>}
   {error&&<p role="alert">{error}</p>}
   {result&&!blocked&&<JointResult {...{result,en,query,search,kind,filter,focus,choose}}/>}
  </div>
 </section>
}

function JointResult({result,en,query,search,kind,filter,focus,choose}:Row){
 const works:Row[]=result.works;
 const language=en?'en':'zh';
 const name=(id:string)=>works.find(w=>w.id===id)?.name||'—';
 const text=(v:Row)=>v?.[language]||v?.zh||v?.en||'';
 const choices:Record<string,string>={'':en?'All':'全部',changed:en?'Order sensitive':'顺序影响默认项',different:en?'Icon changes':'图标内容变化',missing:en?'No stage icon':'未指定生产图标',shared:en?'Shared equipment':'多作品共用',merged:en?'Merged parents':'同源合并',hide:en?'Filtered':'触发屏蔽',keep:en?'Retained':'保留',conditional:en?'Conditional':'条件待核'};
 const hidden=(r:Row)=>r.forward.filters.host.length||r.forward.filters.official.length;
 const visible:Row[]=result.rows.filter((r:Row)=>{
  const match:Row={changed:r.changed,different:r.iconStatus==='different',missing:r.iconStatus==='missing',shared:r.works.length>1,merged:r.forward.merged,hide:hidden(r),keep:!hidden(r),conditional:r.conditional||r.forward.tied||r.reverse.tied};
  return (!kind||match[kind])&&[r.tag,r.eq,r.tech,...r.cards.flatMap((c:Row)=>[c.name.zh,c.name.en,c.alias])].join(' ').toLowerCase().includes(query.trim().toLowerCase());
 });
 const row=visible.find(r=>r.tag+'/'+r.eq===focus)||visible[0];
 const card=(alias:string)=>{
  const c=row.cards.find((c:Row)=>c.alias===alias);
  return c?(text(c.name)||alias)+' · '+name(c.work):'—';
 };
 return <>
  <strong data-joint-summary>{en?'Country/equipment pairs':'国家与装备组合'} {result.rows.length}　{choices.shared} {result.shared}　{choices.changed} {result.changed}　{choices.merged} {result.merged}</strong>
  {works.map(w=><details key={w.id}><summary>{w.name} · {w.managed} {en?'cards':'张联动卡'} · {w.defaults?(en?'Provides defaults':'提供默认项'):(en?'Supplement only':'仅补充')} · {w.warnings.length} {en?'notes':'条提示'}</summary>
   <small>{w.id} · {w.prefix} · {w.standalone?(en?'Standalone':'独立版'):(en?'Patch':'补丁版')} · {w.scoped?'F5.1':'F3.1'}</small>
   {w.warnings.map((msg:string,i:number)=><div key={i}>{msg}</div>)}
  </details>)}
  {result.conflicts.map((c:Row,i:number)=><p role="alert" key={i}>{name(c.source)} / {name(c.peer)} · {c.message}</p>)}
  <details open={!!Object.keys(result.names).length}><summary>{en?'Shared localisation keys':'共用本地化键'} {result.commonNames} · {en?'Conflicting text':'文本冲突'} {Object.keys(result.names).length}</summary>
   {Object.entries<Row>(result.names).map(([k,v])=><div key={k}><strong>{k}</strong>{Object.entries<Row>(v).map(([id,t])=><div key={id}>{name(id)} · {t.zh} / {t.en}</div>)}</div>)}
  </details>
  <small>{en?'F5.1 prediction with imports visible. Ties, conditions and saved designs may differ in game.':'按 F5.1 和导入项可见推算。并列权重、条件限制和已有设计需实机核对。'}</small>
  <div className="preset-row">
   <Select data-joint-filter aria-label={en?'Filter results':'筛选检查结果'} value={kind} onChange={(_,d)=>filter(d.value)}>
    {Object.entries(choices).map(([k,v])=><option key={k} value={k}>{v}</option>)}
   </Select>
   <Input type="search" data-joint-search placeholder={en?'Country, equipment or model':'搜索国家、装备或型号'} value={query} onChange={(_,d)=>search(d.value)}/>
   <span>{visible.length} / {result.rows.length}</span>
  </div>
  <div className="effects-grid">
   <div className="effect-list">
    {!row&&(en?'No matches':'没有匹配项')}
    {visible.map(r=><button key={r.tag+'/'+r.eq} aria-pressed={r===row} onClick={()=>choose(r.tag+'/'+r.eq)}>
     <span>{r.tag} · {r.eq}</span><small>{r.cards.length} {en?'cards':'张联动卡'} · {hidden(r)?choices.hide:choices.keep}{r.changed?' · '+choices.changed:''}</small>
    </button>)}
   </div>
   {row&&<div className="effect-detail" data-joint-detail key={row.tag+'/'+row.eq}>
    <strong>{row.tag} · {row.eq} · {row.tech}</strong>
    {row.conditional||row.forward.tied||row.reverse.tied?<small>{choices.conditional}</small>:null}
    {row.forward.exempt.length>0?<span>{en?'Filter exemption':'屏蔽豁免'} · {row.forward.exempt.map(name).join(' / ')}</span>:
     <span>{en?'Hide host':'屏蔽宿主'} · {row.forward.filters.host.map(name).join(' / ')||'—'}<br/>{en?'Hide vanilla':'屏蔽原版'} · {row.forward.filters.official.map(name).join(' / ')||'—'}</span>}
    <span>{row.iconStatus==='same'?(en?'Identical icon content':'两种顺序图标内容相同'):choices[row.iconStatus]}</span>
    <table><thead><tr><th>{en?'Order':'顺序'}</th><th>{en?'Forward':'正序'}</th><th>{en?'Reverse':'倒序'}</th></tr></thead>
     <tbody>{(en?['Designer','Research','Production','Production icon','Production name']:['选模默认','科研模型','生产模型','生产图标','生产名称']).map((label:string,i:number)=>
      <tr key={label}><th>{label}</th>{[row.forward,row.reverse].map((r:Row,j:number)=>{
       const s=r.stage,k=s?.title;
       return <td key={j}>{[card(r.default),card(s?.research),card(s?.production),s?.icon&&s.icon!=='-'?((s.platform?(en?'Technology':'科技图标'):(en?'Model':'型号图标'))+' · '+s.icon):'—',text(row.titles[k]?.[s?.work])||k][i]||'—'}</td>
      })}</tr>)}</tbody>
    </table>
    {Object.entries<Row>(row.titles).filter(([key])=>key===row.tech||key===row.eq).map(([key,v])=><div key={key}>{key}{Object.entries<Row>(v).map(([id,t])=><div key={id}>{name(id)} · {text(t)}</div>)}</div>)}
    {row.cards.map((c:Row)=><div className="effect-model" key={c.alias}>{text(c.name)||c.alias} · {name(c.work)} · {c.weight/100}<br/><small>{c.parent}</small></div>)}
   </div>}
  </div>
 </>
}
