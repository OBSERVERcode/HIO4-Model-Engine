import SpecialProjectMark from './SpecialProjectMark';
import type {Row} from './api';
import {t} from './i18n';
import CodeName from './CodeName';
import LockStatus from './LockStatus';
export default function PositionRow({special,badge,label,locked,description,selected,onClick}:{special?:Row[];badge?:string;label:string;locked?:boolean;description?:string;selected?:boolean;onClick:()=>void}){
 return <button type="button" className={`position-row ${selected?'position-selected':''}`} onClick={onClick} aria-pressed={!!selected}><span className="position-name"><CodeName level="III" text={label} badge={badge} trailing={<SpecialProjectMark records={special} category/>}/></span><span className="position-meta">{description&&<small>{description}</small>}{locked&&<LockStatus label={t("官方定位已锁定")}/>}</span></button>;
}
