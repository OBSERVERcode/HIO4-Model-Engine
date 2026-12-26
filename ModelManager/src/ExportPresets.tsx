import LoadingRing from './LoadingRing';
import {useState,useEffect} from 'react';
import {Button,Input,Select} from '@fluentui/react-components';
import {type Row,useProjectBridge} from './api';
import type {Options} from './ModOptions';
import {useUiLanguage} from './i18n';

type Settings={icons?:{flags:boolean;renderAll:boolean};form:Options;controls:Row;options:Row};
type Item={name:string;token:string;value:Settings};

export function ExportPresets({stageReady,icons,host,form,controls,options,disabled,apply,revision}:Settings&{
 stageReady:boolean;host:string;revision:number;disabled:boolean;apply:(d:Settings)=>void;
}){
 const en=useUiLanguage()==='en';
 const bridge=useProjectBridge();
 const [items,list]=useState<Item[]>([]);
 const [selected,select]=useState(''),[name,edit]=useState('');
 const [busy,loading]=useState(false),[message,notify]=useState('');
 const [confirm,ask]=useState('');
 const presets=[
  ['vanilla',en?'Vanilla expansion':'原版扩展','vanilla'],
  ['utt',en?'UTT patch':'UTT 整理补丁','utt'],
  ['independent',en?'UTT standalone assets':'UTT 独立兼容作品','utt'],
  ['supplement',en?'Additional models only':'仅补充模型',''],
  ['native',en?'Native only':'纯原生 Mod','']
 ];
 const item=items.find(i=>i.token===selected);
 const existing=items.find(i=>i.name===name.trim());
 async function request(operation='list'){
  loading(true);notify('');ask('');
  const target=operation==='delete'?item:existing;
  try{
   const rows=await bridge<Item[]>('export_presets',{revision,operation,name:target?.name||name.trim(),token:target?.token,
    value:operation==='save'?{form:{mode:form.mode,scope:form.scope,installer:form.installer,instructions:form.instructions,standalone:form.standalone},controls,options,icons}:undefined});
   list(rows);
   select(operation==='save'?rows.find(r=>r.name===name.trim())!.token:'');
   if(operation==='delete')edit('');
   if(operation==='save')notify(en?'Preset saved locally. Project unchanged.':'已保存本机预设，项目未写入。');
  }catch(e){notify(String(e))}
  finally{loading(false)}
 }
 useEffect(()=>{void request()},[host]);
 function load(){
  if(item){
   const d=item.value;
   if(d.form.scope==='stage'&&!stageReady){
    notify(en?'Assign USA research and production models before applying this preset.':'请先配置 UTT 美国科技和生产模型，再应用此阶段预设。');
    return;
   }
   const groups={...controls.filter_groups};
   delete groups[host];
   if(d.controls.filter_groups?.[host])groups[host]=d.controls.filter_groups[host];
   apply({icons:d.icons,form:{...form,...d.form},controls:{...d.controls,...(Object.keys(groups).length?{filter_groups:groups}:{})},options:d.options});
  }else{
   const native=selected==='native',extra=selected==='supplement';
   const utt=host==='utt';
   const groups=utt?{'I/infantry':false}:{};
   apply({form:{...form,scope:'project',mode:native?'native':'enhanced',installer:false,
     standalone:extra||native?form.standalone:selected==='independent'},
    controls:{...controls,multi027:!native,b2f:false,filter_enabled:!native&&!extra,provide_defaults:!native&&!extra,
     hide_host:true,hide_official:true,filter_scope:'imported',utt_extended_only:utt,
     filter_groups:{...controls.filter_groups,[host]:groups}},options});
  }
  notify(en?'Applied. Settings save automatically.':'已应用，设置将自动保存。');
  ask('');
 }
 return <fieldset className="export-presets" disabled={disabled||busy} data-project-busy={busy}>
  <div className="preset-row">
   <strong>{en?'Preset':'配置预设'}</strong>
   <Select data-presets aria-label={en?'Preset':'配置预设'} value={selected} onChange={(_,d)=>{
     select(d.value);edit(items.find(i=>i.token===d.value)?.name||'');notify('');ask('');
   }}>
    <option value="">{en?'Choose a preset':'选择预设'}</option>
    <optgroup label={en?'Built in':'内置方案'}>{presets.map(([key,label,kind])=>
     <option key={key} value={key} disabled={!!kind&&kind!==host}>{label}</option>)}</optgroup>
    {!!items.length&&<optgroup label={en?'Local':'本机预设'}>{items.map(i=><option key={i.token} value={i.token}>{i.name}</option>)}</optgroup>}
   </Select>
   <Button data-preset-apply disabled={!selected||busy||disabled} onClick={load}>{en?'Apply':'应用'}</Button>
   <details><summary>{en?'Save or manage':'保存与管理'}</summary>
    <div className="preset-row">
     <Input data-preset-name aria-label={en?'Preset name':'预设名'} placeholder={en?'New name to save a copy':'输入新名称可另存副本'} maxLength={64} value={name}
      onChange={(_,d)=>{edit(d.value);ask('');notify('')}}/>
     <Button data-preset-save disabled={!name.trim()||busy||disabled} onClick={()=>existing?ask('save'):void request('save')}>{en?'Save current settings':'保存当前配置'}</Button>
     <Button disabled={!item||busy||disabled} onClick={()=>ask('delete')}>{en?'Delete selected':'删除所选'}</Button>
     <Button disabled={busy||disabled} onClick={()=>void request()}>{busy&&<LoadingRing/>}{en?'Refresh':'刷新'}</Button>
    </div>
    <small>{en?'Local presets include delivery, rules and formats for this host. Project details, paths and manual pools stay private.':'本机预设按宿主保存导出方式、模型规则及名称格式。项目资料、路径和手写原生池不随预设转移。'}</small>
   </details>
  </div>
  {confirm&&<div className="preset-row" role="alert">
   {confirm==='save'?(en?'Overwrite':'覆盖')+' “'+existing?.name+'” ?':(en?'Delete':'删除')+' “'+item?.name+'” ?'}
   <Button onClick={()=>void request(confirm)}>{en?'Confirm':'确定'}</Button>
   <Button onClick={()=>ask('')}>{en?'Cancel':'取消'}</Button>
  </div>}
  {message&&<small role="status">{message}</small>}
 </fieldset>
}
