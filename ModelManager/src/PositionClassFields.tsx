import {t} from './i18n';
import LevelLabel from './LevelLabel';
import {Field,Input} from '@fluentui/react-components';
import Select from './SearchSelect';
import LockStatus from './LockStatus';
import {positionCatalogue,type PositionMode} from './positionCatalog';
import type {State,Row} from './api';
export default function PositionClassFields({state,mode,row,onChange,lockedName=false}:{state:State;mode:PositionMode;row:Row;onChange:(r:Row)=>void;lockedName?:boolean}){
 const cats=positionCatalogue(state,mode,true),major=mode==='game'?row.major_class:row.major,mid=mode==='game'?row.subrange:row.group,parent=cats.find(c=>c.code===major);
 function changeMajor(code:string){const c=cats.find(x=>x.code===code);onChange(mode==='game'?{...row,major_class:code,subrange:'',branch:c?.branch}:{...row,major:code,group:'',subrange:'',branch:c?.branch});}
 return <><Field label={<LevelLabel name={t("所属装备类别")} level="I"/>}><Select value={major||''} onChange={e=>changeMajor(e.target.value)}><option value="">{t("选择装备类别")}</option>{cats.map(c=><option key={c.code} value={c.code}>{c.code} {t(c.name)}</option>)}</Select></Field><Field label={<LevelLabel name={t("所属装备系列")} level="II"/>}><Select value={mid||''} onChange={e=>{const m=parent?.children.find((x:Row)=>x.key===e.target.value);onChange(mode==='game'?{...row,subrange:e.target.value}:{...row,group:e.target.value,subrange:m?.sourceKey||m?.key||row.subrange});}}><option value="">{t("选择装备系列")}</option>{parent?.children.map((m:Row)=><option key={m.key} value={m.key}>{m.code} {t(m.name)}</option>)}</Select></Field><Field label={<LevelLabel name={t("具体定位缩写")} level="III"/>}><Input value={row.code||''} onChange={(_,d)=>onChange({...row,code:d.value})}/></Field><Field label={<span className="link-position-label">{t("具体定位名称")}{lockedName&&<LockStatus label={t("游戏名称已锁定")}/>}</span>}><Input readOnly={lockedName} value={row.name||''} onChange={(_,d)=>onChange({...row,name:d.value})}/></Field></>;
}
