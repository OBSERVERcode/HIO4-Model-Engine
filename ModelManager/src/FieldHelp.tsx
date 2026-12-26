import {useAdvanced,FieldLabel} from './DisplayMode';
import fields from '../shared/route_fields.json';
import englishFields from './fieldHelp.en.json';
import {t, uiLanguage} from './i18n';

const detailsByKey = new Map(fields.map(field => [field.key, field]));
const translations: Readonly<Record<string, {label: string; meaning: string}>> = englishFields;

export default function FieldHelp({field, label, reference=false}: {field: string; label?: string; reference?: boolean}) {
  const advanced = useAdvanced();
  const info = detailsByKey.get(field);
  const english = uiLanguage() === 'en';
  const details = (english ? translations[field] : undefined) ?? info;
  const punctuation = english ? '. ' : '。';
  return <span className="field-label" title={[details?.meaning,info&&t(info.require)].filter(Boolean).join(punctuation)}>
    {field==='archetype'?<FieldLabel id={field}/>:<>{(label||details?.label)?(label||details?.label)+' ':null}{(advanced||reference||!(label||details?.label))&&<code>{field}</code>}</>}
    {(advanced||reference) && details && info && <small style={{display: 'block', fontWeight: 400, marginTop: 4}}>
      {details.meaning.replace(/[.。]$/, '')}{punctuation}{t(info.require)}{punctuation.trimEnd()}
    </small>}
  </span>;
}
