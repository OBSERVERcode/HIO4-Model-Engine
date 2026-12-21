import {t as uiText} from './i18n';
import {FieldLabel,useAdvanced} from './DisplayMode';
import {Branch} from './NativeFields';
import type {Row} from './api';
import type {Tier} from './GameBinding';
import type {NameFields} from './NameFields';

export type BindingInfo={uid:string;id:string;name:string;key:string;entity:string;icon:string;weight:string;iconWeight:string;input:Row};
type Source={tag:string;tier:Tier;simple:boolean;primary:string;cards:BindingInfo[];settings:Row;icons:Row[];ids:Record<string,string>;names:NameFields};
const q=JSON.stringify;
function text(n?:Row){
 if(!n)return '原版';
 if(n.mode==='key'||n.key)return '{ 键 = '+(n.key||'…')+' }';
 if(n.mode==='text'||n.zh||n.en)return '{ 简中 = '+q(n.zh||n.en||'')+' 英文 = '+q(n.en||n.zh||'')+' }';
 return n.mode||'原版';
}
export function PluginFields({source:s,rules,jump}:{source:Source;rules:Row[];jump:(v:Row)=>void}){
 const {tier,settings,ids,primary,cards,icons}=s;
 const art=(cfg:Row,key:string,stage:string)=>{
    const v=cfg[key]||(stage==='设计器'?'最高权重':'原版');
    if(v==='图库')return q(icons.find(i=>i.icon_uid===cfg.图片)?.relative_path||'未指定');
    const value=ids[v]||v;
    return stage==='设计器'&&key!=='装备匹配'?'{ '+(cfg[key+'选中']?'选中':'预览')+' = '+value+' }':value;
 };
 const stage=(k:string)=>{
    const cfg=settings[k]||{};
    const props:string[]=[];
    if(k==='生产'&&!s.simple)props.push('类型 = 空底盘');
    for(const label of k==='科技'?['名称','描述']:k==='生产'?['名称','副标题']:['名称']){
       props.push(label+' = '+(k==='设计器'?'自动':text(cfg[label])));
    }
    for(const label of k==='设计器'?['图标','模型','装备匹配']:['图标','模型'])props.push(label+' = '+art(cfg,label,k));
    if(k==='设计器')for(const label of ['选模换图','选模换名','保护输入','覆盖原版型号名']){
       const on=label==='选模换名'||(cfg[label]??(label==='选模换图'));
       props.push(label+' = '+(on?'是':'否'));
    }
    return props;
 };
 const by=(path:string,label:string)=>{
    const node=rules.find(r=>r.path===path);
    return node?.children.find((r:Row)=>r.label===label)||node;
 };
 const preview=(label:string,rows:string[],ref:Row)=>{
    if(!ref)return null;
    return <Branch key={label} jump={jump} node={{...ref,label,children:rows.map(code=>{
       const field=code.split(' = ')[0];
       const r=by('interface_config.py',({类型:'空底盘',图标:'资源字段',模型:'资源字段',装备匹配:'资源字段',选模换名:'选模换名',保护输入:'联动规则',选模换图:'联动规则',覆盖原版型号名:'联动规则'} as Record<string,string>)[field]||'阶段字段');
       const destination=field==='国家'||field==='命名空间'?by('plugin_export.py','国家与命名空间'):
          ref.path==='plugin_export.py'?(field==='名称'?by('plugin_export.py','卡片名称'):ref):r;
       return {...(destination||ref),code,label:field+'规则'};
    })}}/>;
 };
 return <>
  {preview('导入预览 · '+tier.equipment,['国家 = '+s.tag,'命名空间 = H4MM','默认 = '+(ids[primary]||'最高权重'),'屏蔽 = 导入时'],by('plugin_export.py','默认与屏蔽'))}
  {['科技','生产','设计器'].map(k=>preview(k+' · 预览',stage(k),by('interface_config.py','阶段字段')))}
  {cards.map(c=>preview('型号 · '+c.name+' · '+c.id,['实体 = '+c.entity,'图标 = '+q(c.icon),'名称 = '+text(c.input),'权重 = '+c.weight,'图标权重 = '+c.iconWeight],by('plugin_export.py','型号、图标与权重')))}
 </>;
}

export function RoleInfo({source:s,current,iconId,icon,entity,title,subtitle,actualIcon,actualModel,children}:{
 source:Source;current:string;iconId:string;icon?:Row;entity:string;title:string;subtitle:string;actualIcon:string;actualModel:string;children:React.ReactNode;
}){
 const advanced=useAdvanced();
 const {tier:t,tag,names,cards,primary}=s;
 const main=cards.find(x=>x.uid===primary);
 const pic=cards.find(x=>x.uid===iconId);
 const model=cards.find(x=>x.uid===current);
 const item=(label:string,value?:string,id?:string)=>value?<div key={label}><dt>{id?<FieldLabel id={id}/>:uiText(label)}</dt><dd>{value}</dd></div>:null;
 return <div data-role-info={t.equipment} className="gi-role-info">
   <section><strong>{names.position.value||t.name} · {t.year}</strong>
     <small>{tag} · {subtitle}</small>
     <dl>{item('装备族',t.family,'archetype')}{t.projectOnly?item('特殊项目',t.technology):item('科研',t.technology,'technology')}{item('具体装备',t.equipment,'equipment')}
      {advanced&&<>{item('装备定位',t.role,'role')}{item('基础装备',t.base,'base')}
      {item('父级装备',t.parent,'parent')}{item('可视等级',t.level,'visual_level')}
      {item('单位',t.unit)}{item('sprite',t.sprite)}{item('定位键',names.position.key)}{item('类型键',names.type.key)}</>}</dl>
   </section>
   <section><strong>{uiText("当前预览")}</strong>
    {children}
    <dl>{item('名称',title)}{item('模型',actualModel)}{advanced&&<>{item('实体',entity||uiText('尚未解析'))}{item('模型权重',model?.weight)}</>}
      {item('图标',actualIcon)}{advanced&&<>{item('图标文件',icon?.relative_path||icon?.texturefile||icon?.key||uiText('尚未解析'))}{item('图标权重',pic?.iconWeight)}</>}
      {item('默认型号',main?.name||uiText('沿用宿主'))}{advanced&&<>{item('型号名称键',model?.key)}{item('设计预填键',names.prefill.path)}</>}</dl>
   </section>
   <section><strong>{uiText("图标与模型绑定 ·")} {cards.length}</strong>
     {!cards.length&&<small>{uiText("此定位没有直接部署的型号。")}</small>}
     {cards.map(c=><details key={c.uid}><summary>{c.name}{primary===c.uid?uiText("· 默认"):''}</summary>
       <dl>{advanced&&<>{item('卡片 ID',c.id)}{item('名称键',c.key)}{item('原始实体',c.entity)}{item('图标文件',c.icon)}</>}{item('模型权重',c.weight)}{item('图标权重',c.iconWeight)}</dl></details>)}
   </section>
 </div>;
}
