import {Field,Input} from '@fluentui/react-components';
import rules from '../shared/asset_prefix.json';
import initials from '../shared/pinyin_initials.json';
import type {Row} from './api';
import {useUiLanguage} from './i18n';

export function projectPrefixes(project:Row){
 const legacy=project.file_prefix===rules.legacyDefault[0]&&project.symbol_prefix===rules.legacyDefault[1];
 return {file_prefix:String(project.file_prefix??''),symbol_prefix:legacy?'':String(project.symbol_prefix??'')};
}
export type Prefixes=ReturnType<typeof projectPrefixes>;

export const workAuthor=(project:Row)=>String(project.export_settings?.author??project.author??'');
export function authorInitials(author:string){
 let result='';
 for(const ch of author){
  const cp=ch.codePointAt(0)!;
  if(/[A-Za-z0-9]/.test(ch))result+=ch;
  else if(cp>=0x3400&&cp<=0x9fff){
   const initial=initials[cp-0x3400];
   result+=initial==='-'?'U'+cp.toString(16):initial;
  }else if(/[\p{L}\p{N}]/u.test(ch))result+='U'+cp.toString(16);
 }
 return result.toUpperCase();
}

// Mirror owned_assets.namespace for the unsaved draft. The kernel validates again on save.
export function prefixPreview(host:string,value:Prefixes,author:string,en:boolean){
 const parts=[value.file_prefix];
 if(!author.trim()&&value.symbol_prefix)parts.push(value.symbol_prefix);
 if(parts.some(p=>!/^[A-Za-z][A-Za-z0-9_]*$/.test(p)))
  return {error:en?'Start each prefix with a letter. Use A–Z, a–z, digits and underscores only.':'前缀须以英文字母开头，只能包含英文字母、数字和下划线。'};
 let combined=[...new Set(parts.map(p=>p.toUpperCase()))].join('_');
 if(combined.length>rules.maxCombined)
  return {error:en?`Combined prefix exceeds ${rules.maxCombined} characters.`:`前缀合并后超过 ${rules.maxCombined} 个字符。`};
 const suffix=authorInitials(author);
 if(suffix&&suffix!==combined)combined+='_'+suffix;
 const aliases:Record<string,string>=rules.legacy;
 const source=Object.hasOwn(aliases,combined)?aliases[combined]:combined;
 const start=host.toUpperCase()+'_';
 const full=source.startsWith(start)?source:start+source;
 const output=full.slice(0,rules.maxOutput).replace(/_+$/,'');
 return {output,shortened:full!==output};
}

export function PrefixFields({host,value,author,change,standalone=false}:{
 host:string;value:Prefixes;author:string;change:(key:keyof Prefixes,value:string)=>void;standalone?:boolean
}){
 const en=useUiLanguage()==='en';
 const preview=prefixPreview(host,value,author,en);
 return <div className="asset-fields">
  <div className="mod-fields">
   <Field required label={en?'File prefix':'文件前缀'}><Input data-file-prefix value={value.file_prefix} onChange={(_,d)=>change('file_prefix',d.value)}/></Field>
   <Field label={en?'Author initials':'作者首字母'}><Input data-author-initials readOnly value={authorInitials(author)} placeholder={en?'Enter the author above':'在上方填写作者'}/></Field>
   {!author.trim()&&value.symbol_prefix&&<Field label={en?'Legacy fallback':'未署名时沿用的旧符号前缀'}><Input data-symbol-prefix value={value.symbol_prefix} onChange={(_,d)=>change('symbol_prefix',d.value)}/></Field>}
  </div>
  <div data-asset-prefix={standalone||undefined} data-prefix-preview aria-live="polite">
   {preview.error?<span role="alert">{preview.error}</span>:<>
    {standalone?(en?'Private asset prefix':'独立资源前缀'):(en?'Generated prefix':'实际输出前缀')} · <strong>{preview.output}</strong>
    {preview.shortened&&<span data-prefix-shortened> · {en?`Shortened to fit ${rules.maxOutput} characters. Check for conflicts.`:`已截短至 ${rules.maxOutput} 字符以内，请检查重名。`}</span>}
   </>}
  </div>
  <small>{en?'The prefix combines the host, file prefix and author. Chinese characters use pinyin initials. Letters and digits are retained.':'按科技宿主、文件前缀、作者首字母组合。与标准名称一致，汉字取拼音首字母，保留英文字母和数字。'}</small>
 </div>;
}
