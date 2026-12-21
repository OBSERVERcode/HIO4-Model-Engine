import type {Row} from './api';
export function suffixFromName(name:string,base:string){
 const value=(name||'').trim(),prefix=(base||'').trim();
 return prefix&&value.startsWith(prefix+' ')?value.slice(prefix.length).trim():value===prefix?'':value;
}
export function variantNames(model:Row,base:Row):Row{
 if(model.independent_variant_name)return {name_en:model.name_en,name_zh:model.name_zh};
 const en=base.name_en||'',zh=base.name_zh||en;
 const suffix=model.variant_suffix??suffixFromName(model.name_en,en);
 const suffixZh=model.variant_suffix_zh??(model.variant_suffix!==undefined?'':suffixFromName(model.name_zh,zh));
 return {variant_suffix:suffix,variant_suffix_zh:suffixZh,name_en:[en,suffix].filter(Boolean).join(model.variant_separator??' '),name_zh:[zh,suffixZh||suffix].filter(Boolean).join(model.variant_separator??' ')};
}
