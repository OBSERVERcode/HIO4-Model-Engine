import {t as uiText} from './i18n';
import {type Row} from './api';

export type Jump={tag:string;slot:string;uid:string;production?:string;binding?:{key:string;role:string;options:{uid:string;name:string}[];weight?:string}};
export type Tier={special?:Row[];projectOnly?:boolean;production_defaults?:Partial<Record<'zh'|'en',string>>;research_defaults?:Partial<Record<'zh'|'en',string>>;defaults:Partial<Record<'zh'|'en',string>>;names:{roles:string[];prefill:string};role:string;name:string;equipment:string;year:number;technology:string;base:string;unit?:string;family:string;number:number;level:string;parent:string;sprite:string;tech_file:string;equipment_file:string};
export const nameParts=[['','模型名称 · 设计标题 / 图标 / 3D']];
export function canonical(card:Row={}):Row{
 if(card.unified||!(card.model_key||card.model_zh||card.model_en))return card;
 return {...card,zh:card.model_zh||card.zh,en:card.model_en||card.en,key:card.model_key||''};
}
export const enabledIcon=(i:Row)=>!i.deleted&&i.enabled!==false&&!!i.relative_path;
export function mergedCard(shared:Row={},local:Row={}){
 shared=canonical(shared);local=canonical(local);
 const merged={...shared};
 for(const [prefix] of nameParts){
   if(local[prefix+'key']||local[prefix+'zh']||local[prefix+'en']){
      delete merged[prefix+'key'];
      if(local[prefix+'key'])merged[prefix+'key']=local[prefix+'key'];
   }
 }
 for(const [k,v] of Object.entries(local))if(v!==''&&v!=null)merged[k]=v;
 return merged;
}
export function labelFor(m:Row,c:Row,lang:string,role:string):string{
 const name=c.key||c[lang];
 if(name)return name;

 return (lang==='zh'&&m?.linked_names?.[role])||m?.['name_'+lang]||m?.name_zh||m?.name_en||m?.source_entity||'未绑定';
}
export function issue(card:Row,icons:Row[]){
 for(const [p,label] of nameParts){
    if(card[p+'key']&&!/^[A-Za-z0-9_]+$/.test(card[p+'key']))return uiText(label)+' '+uiText('的本地化键无效');
    if(['zh','en'].some(k=>/["\r\n]/.test(card[p+k]||'')))return uiText(label)+' '+uiText('不能包含英文双引号或换行');
 }
 if(card.icon&&card.icon!=='原版'&&!icons.some(i=>enabledIcon(i)&&i.icon_uid===card.icon))return '已绑定图标不可用，请重新选择';
 return '';
}
export function CardFields({card,patch,model,role='',icons,shared=false}:{card:Row;patch:(v:Row)=>void;model:Row;role?:string;icons:Row[];shared?:boolean}){
 card=canonical(card);
 return <div className="gi-name-fields">
 {nameParts.map(([p,label])=><fieldset key={p}>
  <legend>{uiText(label)}</legend>
  <small className="gi-inline-code">{uiText("插件 ·")} {p==='model_'?uiText("模型名称"):p==='icon_'?uiText("图标名称"):uiText("名称")} = {'{ '+(card[p+'key']?uiText("键 =")+card[p+'key']:uiText("简中 =")+JSON.stringify(card[p+'zh']||'…')+uiText("英文 =")+JSON.stringify(card[p+'en']||'…'))+' }'}</small>
  {['zh','en','key'].map(k=><label key={k}>{k==='zh'?uiText("简中"):k==='en'?uiText('英文'):uiText('键')}
    <input aria-label={uiText(label)+' '+k} data-binding-field={p+k} data-name={k} value={card[p+k]||''}
     placeholder={k==='key'?uiText("留空使用文本"):p?uiText("跟随设计名"):labelFor(model,shared?{}:model.game_card||{},k,role)}
     onChange={e=>patch({zh:card.zh||'',en:card.en||'',unified:true,[k]:e.target.value,key:k==='key'?e.target.value:''})}/>
  </label>)}
  {card[p+'key']&&<small>{uiText("优先使用键，填写文本将取消键引用。")}</small>}
 </fieldset>)}
 {shared&&<label>{uiText("共享图标")} <code>icons = {'{ … }'}</code><select aria-label={uiText("共享图标")} value={card.icon||''} onChange={e=>patch({icon:e.target.value})}>
   <option value="">{uiText("按部署自动匹配")}</option><option value="原版">{uiText("宿主默认")}</option>
   {icons.filter(enabledIcon).map(i=><option key={i.icon_uid} value={i.icon_uid}>{i.game_tag} · {i.relative_path.split('/').pop()}</option>)}
 </select></label>}
 </div>
}


export function SlotFields({jump,card,model,icons,change}:{jump:Jump;card:Row;model:Row;icons:Row[];change:(v:Row)=>void}){
 const scope=jump.binding!;
 const patch=(v:Row)=>change({...canonical(card),...v});
 return <details className="gi-library gi-local" open>
   <summary>{uiText("当前定位 ·")} {jump.tag} · {jump.slot}</summary>
   <small>{uiText("仅覆盖当前国家的此档位。留空沿用国家部署或模型库设置。")}</small>
   <CardFields card={card} model={model} role={scope.role} icons={icons} patch={patch}/>
   <div className="gi-name-fields">
     <label>{uiText("3D 模型")}<select aria-label={uiText("绑定模型")} value={card.model||''} onChange={e=>patch({model:e.target.value})}>
       <option value="">{uiText("跟随源型号")}</option>
       {scope.options.map(o=><option key={o.uid} value={o.uid}>{o.name}</option>)}
     </select></label>
     <label>{uiText("模型与图标自动权重")}<output data-slot-weight>{scope.weight}</output></label>
     <label>{uiText("型号图标")}<select aria-label={uiText("型号图标")} value={card.icon||''} onChange={e=>patch({icon:e.target.value})}>
       <option value="">{uiText("自动匹配")}</option><option value="原版">{uiText("宿主默认")}</option>
       {icons.filter(enabledIcon).map(i=><option key={i.icon_uid} value={i.icon_uid}>{i.game_tag} · {i.relative_path.split('/').pop()}</option>)}
     </select></label>
     <button type="button" onClick={()=>change({})}>{uiText("清除当前定位覆盖")}</button>
   </div>
 </details>
}
