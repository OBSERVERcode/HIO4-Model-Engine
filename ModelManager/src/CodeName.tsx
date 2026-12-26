import type {ReactNode} from 'react';
import {HostBadge} from './HostBadge';
import {t} from './i18n';
import {displayCode} from './displayCodes';
export default function CodeName({badge,text,code,name,level,trailing,caption}:{caption?:ReactNode;trailing?:ReactNode;badge?:string;text?:string;code?:string;name?:string;level?:'I'|'II'|'III'|'IV'|'V'}){
 const match=text?.match(/^([A-Z][A-Z0-9_/-]*|未映射)\s+(.+)$/);
 const abbreviation=code||match?.[1]||(/^(全部|All\b)/i.test(text||'')?'ALL':undefined),label=t(name||match?.[2]||text||'');
 const title=<span className="code-title">{caption??label}<HostBadge label={badge}/>{trailing}</span>;
 return abbreviation?<span className={`code-name${level?' has-level':''}`}><span className="code-badge" style={{fontSize:displayCode(abbreviation).length>6?'9px':undefined,whiteSpace:displayCode(abbreviation).length>8?'normal':undefined,overflowWrap:'anywhere'}} title={abbreviation}>{displayCode(abbreviation)}</span>{level&&<span className="level-badge">{level}</span>}{title}</span>:level?<span className="level-label"><span className="level-badge">{level}</span>{trailing||badge?title:label}</span>:<span>{trailing||badge?title:label}</span>;
}
