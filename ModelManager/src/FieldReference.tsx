import {t} from './i18n';
import fields from '../shared/route_fields.json';
import FieldHelp from './FieldHelp';
export default function FieldReference({group}:{group:string}){return <details><summary>{t(group)}{t("：全部字段作用与输入要求")}</summary>{fields.filter(r=>r.group===group).map(r=><p key={r.key}><FieldHelp reference field={r.key}/></p>)}<p>{t("字段含义与验证范围见 docs/字段字典.md。")}</p></details>;}
