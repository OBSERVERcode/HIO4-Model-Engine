import type {Row} from './api';
export function suffixFromName(name:string,base:string){
 const value=(name||'').trim(),prefix=(base||'').trim();
 return prefix&&value.startsWith(prefix+' ')?value.slice(prefix.length).trim():value===prefix?'':value;
}
export function variantNames(model:Row,base:Row):Row{
 if(model.independent_variant_name)return {name_en:model.name_en,name_zh:model.name_zh};
 const en=base.name_en||base.name_zh||'',zh=base.name_zh||en;
 const suffix=model.variant_suffix??suffixFromName(model.name_en,en);
 const suffixZh=model.variant_suffix_zh??(model.variant_suffix!==undefined?'':suffixFromName(model.name_zh,zh));
 return {variant_suffix:suffix,variant_suffix_zh:suffixZh,name_en:[en,suffix].filter(Boolean).join(model.variant_separator??' '),name_zh:[zh,suffixZh||suffix].filter(Boolean).join(model.variant_separator??' ')};
}

// Existing independent names remain intact until the user edits their suffix.
export function editableSuffixes(model:Row,base:Row){
 const en=base.name_en||base.name_zh||'',zh=base.name_zh||en;
 const parts=(value:string,prefix:string)=>{
  const name=(value||'').trim();
  if(!prefix||!name.toLowerCase().startsWith(prefix.toLowerCase()))return undefined;
  const tail=name.slice(prefix.length);
  return {suffix:tail.replace(/^[ -]/,'').trim(),separator:tail.startsWith('-')?'-':!tail||tail.startsWith(' ')?' ':''};
 };
 const english=parts(model.name_en,en),chinese=parts(model.name_zh,zh);
 const independent=model.independent_variant_name;
 return {en,zh,
  variant_separator:independent?(english||chinese)?.separator??' ':model.variant_separator??' ',
  variant_suffix:independent?english?.suffix??'':model.variant_suffix??english?.suffix??'',
  variant_suffix_zh:independent?chinese?.suffix??'':model.variant_suffix_zh??chinese?.suffix??'',
  original:independent&&(!english||!chinese)?[model.name_en,model.name_zh].filter(Boolean).join(' / '):''};
}
