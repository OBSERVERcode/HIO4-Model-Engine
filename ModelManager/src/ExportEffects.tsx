import IconFrame from './IconFrame';
import {useState} from 'react';
import {Button,Input,Select,Spinner} from '@fluentui/react-components';
import {useUiLanguage} from './i18n';
import {type State,type Row,useProjectBridge,useProjectId} from './api';
import type {Options} from './ModOptions';

type Props={state:State;section:string;options:Row;controls:Row;delivery:Options;native:string;disabled:boolean;onOpen?:(uid:string)=>void};
export function ExportEffects({state,section,options,controls,delivery,native,disabled,onOpen}:Props){
 const bridge=useProjectBridge();
 const project=useProjectId();
 const en=useUiLanguage()==='en';
 const [tag,country]=useState('USA'),[eq,choose]=useState(''),[query,search]=useState('');
 const [kind,filter]=useState(''),[lang,language]=useState(en?'en':'zh');
 const [busy,loading]=useState(false);
 const [cache,update]=useState<{key:string;result?:Row;error?:string}>();
 const input={revision:state.project.revision,options,controls,delivery:{mode:delivery.mode,scope:delivery.scope},native};
 const key=JSON.stringify(input);
 const result=key===cache?.key?cache.result:undefined;
 async function refresh(){
  loading(true);
  try{update({key,result:await bridge<Row>('export_effects',input)})}
  catch(e){update({key,error:String(e)})}
  finally{loading(false)}
 }
 const reason:Record<string,string>=en?{
  disabled:'Filtering off',category:'Category exempt',vanilla:'Vanilla tier or tech',no_baseline:'No vanilla baseline',
  unknown:'Unresolved route',none:'No imported model',conditional:'Runtime condition',hide:'Filter',keep:'Keep',all:'All equipment',
  imports:'Imported models',empty:'No enhanced cards'
 }:{disabled:'未开启屏蔽或未选来源',category:'II 级分类豁免',vanilla:'原版档位或共用科技',no_baseline:'缺少原版基准',
  unknown:'定位无法确认',none:'没有导入模型',conditional:'取决于游戏条件',hide:'屏蔽',keep:'保留',all:'全部装备',
  imports:'有导入模型',empty:'无增强分配，无法导出'};
 const active=result?.tags.includes(tag)?tag:result?.tags[0];
 const entries=(result?.equipment||[]).map((r:Row)=>{
  const cards:Row[]=r.cards.filter((c:Row)=>c.tags.includes(active)||c.tags.includes('*'));
  const causes:string[]=result!.empty?['empty']:!result!.sources.length?['disabled']:r.reasons.length?r.reasons:
   result!.scope==='all'||cards.some(c=>!c.conditional)?[]:cards.length?['conditional']:['none'];
  const status=!causes.length?'hide':causes.includes('conditional')?'conditional':'keep';
  return {...r,cards,status,causes};
 }) as Row[];
 const counts=(k:string)=>entries.filter(r=>r.status===k).length;
 const visible=entries.filter(r=>(!kind||(kind==='imports'?r.cards.length:r.status===kind))&&
   [r.eq,r.role,r.technology,r.year,r.type[lang],...r.cards.map((c:Row)=>c.name[lang])].join(' ').toLowerCase().includes(query.trim().toLowerCase()))
   .sort((a,b)=>Number(!!b.cards.length)-Number(!!a.cards.length));
 const row=visible.find(r=>r.eq===eq)??visible[0];
 const stage=row?.stages[active]||row?.stages['*'];
 const host=en?'Host':'沿用宿主';
 const labels:Record<string,string>=en?{hide_host:'Host Mod',hide_official:'Base game & DLC'}:{hide_host:'宿主 Mod',hide_official:'原版及 DLC'};
 const scope=section==='titles'?(en?'Equipment names':'真实装备名称预览'):section==='rules'?(en?'Filter preview':'屏蔽结果预览'):(en?'Equipment & filters':'装备与屏蔽预览');
 if(section==='basic')return null;
 return <section className="settings-block export-effects" data-effects data-project-busy={busy}>
  <header><strong>{scope}</strong>
   <Button data-effects-refresh disabled={disabled||busy||delivery.scope==='stage'} onClick={()=>void refresh()}>{en?'Preview draft':'预览当前设置'}</Button>
   {busy&&<Spinner size="tiny"/>}
  </header>
  <div className="setting-body">
   <small>{delivery.scope==='stage'?(en?'Use the legacy UTT USA export check.':'旧版 UTT 美国专用补丁请使用检查导出。'):
    cache&&cache.key!==key?(en?'Settings changed. Refresh the preview.':'设置已变化，请重新预览。'):
    (en?'Current work only. Runtime conditions and load order may change the result.':'只计算本作品。实际可见性还取决于游戏条件和加载顺序。')}</small>
   {cache?.key===key&&cache.error&&<p role="alert">{cache.error}</p>}
   {result&&<>
    {[...(result.issues||[]),...result.title_errors].map((msg:string)=><p role="alert" key={msg}>{en?'Export blocked · ':'导出受阻 · '}{msg}</p>)}
    <div className="preset-row" data-effects-summary>
     <Select aria-label={en?'Country':'国家'} data-effects-country value={active} onChange={(_,d)=>country(d.value)}>
      {result.tags.map((k:string)=><option key={k}>{k}</option>)}
     </Select>
     <Select aria-label={en?'Language':'语言'} value={lang} onChange={(_,d)=>language(d.value)}>
      <option value="zh">中文</option><option value="en">English</option>
     </Select>
     <Input type="search" placeholder={en?'Find equipment or model':'搜索装备、型号或年份'} value={query} onChange={(_,d)=>search(d.value)}/>
     <Select data-effects-filter aria-label={scope} value={kind} onChange={(_,d)=>filter(d.value)}>
      {['','imports','hide','keep','conditional'].map(k=><option key={k} value={k}>{reason[k||'all']}</option>)}
     </Select>
     <span>{['hide','keep','conditional'].map(k=>reason[k]+' '+counts(k)).join(' · ')}</span>
    </div>
    <small>{en?'Filter sources':'屏蔽来源'} · {result.sources.map((k:string)=>labels[k]).join(' + ')||'—'}　{en?'Unmapped':'未映射'} {result.skipped}</small>
    {result.empty&&<strong role="alert">{reason.empty}</strong>}
    <div className="effects-grid">
     <div className="effect-list">
      {!row&&(en?'No matching equipment':'没有匹配的装备')}
      {visible.map(r=><button key={r.eq} data-effect={r.eq} data-decision={r.status} aria-pressed={r===row} onClick={()=>choose(r.eq)}>
       <span>{r.type[lang]||r.eq} · {r.year||'—'} · {r.cards.length}</span>
       <small>{reason[r.status]} · {r.eq}</small>
      </button>)}
     </div>
     {row&&<div className="effect-detail" data-effects-detail>
      <strong>{row.eq} · {row.technology}</strong>
      <div>{reason[row.status]} · {row.causes.map((r:string)=>reason[r]).join(' / ')||
       (result.scope==='all'?reason.all:reason.imports)}</div>
      {row.decisions.map((d:Row,i:number)=><small key={i}>{d.groups.join(', ')||d.role} · {d.year||'—'} / {en?'Vanilla max':'原版上限'} {d.vanilla_max||'—'} · {reason[d.reason]||(en?'Eligible':'符合范围')}</small>)}
      {!!result.title_errors.length?<small>{en?'Resolve title conflicts before comparing names.':'请先解决名称冲突，再比较标题。'}</small>:<table><thead><tr><th>{en?'Field':'名称'}</th><th>{en?'Host key text':'宿主键文本'}</th><th>{en?'This work':'本作品'}</th></tr></thead>
       <tbody>
        <tr><th>Name1 · {en?'Research':'科研'}</th><td>{row.original[lang]||'—'}</td><td>{row.changed.includes(row.technology)?row.research[lang]:host}</td></tr>
        <tr><th>Name3 · {en?'Blank card':'空白生产卡'}</th><td title={en?'Host candidate':'宿主候选'}>{row.national[active]?.[lang]||row.base[lang]}</td><td title={stage?.key}>{stage?.production?.[lang]||host}</td></tr>
        <tr><th>Name4 · {en?'Type':'装备类型'}</th><td>{row.base[lang]}</td><td>{row.changed.includes(row.eq)?row.type[lang]:host}</td></tr>
       </tbody>
      </table>}
      <small>{en?'Blank cards show a host candidate. Named designs may differ. Unresolved text shows the key.':'空白卡以宿主候选名作对照。具名设计可能不同，未找到译文时显示键。'}</small>
      {stage&&<small>{en?'Default model':'默认模型'} · {stage.entity}<br/>{en?'Production art':'生产图标'} · {stage.icon==='-'?(en?'Host fallback':'宿主回退'):stage.icon}</small>}
      {row.cards.map((c:Row,i:number)=><div key={i} className="effect-model">
       {c.resource&&<IconFrame><img loading="lazy" alt={en?'Model icon':'型号图标'} src={'/api/resource?project='+encodeURIComponent(project)+'&uid='+encodeURIComponent(c.resource)+'&preview=1'} onError={e=>{e.currentTarget.hidden=true}} key={c.resource}/></IconFrame>}
       <strong>{c.origin} · {c.linked?'Name6':en?'No name link':'不联动名称'} · {c.name[lang]||c.entity}</strong>
       <small>{[c.key,c.conditional&&reason.conditional,c.inherited&&((en?'Inherited from ':'继承自 ')+c.inherited),c.entity,c.icon].filter(Boolean).join(' · ')}</small>
       {c.uid&&onOpen&&<Button size="small" onClick={()=>onOpen(c.uid)}>{en?'Edit model':'编辑型号'}</Button>}
      </div>)}
     </div>}
    </div>
   </>}
  </div>
 </section>
}
