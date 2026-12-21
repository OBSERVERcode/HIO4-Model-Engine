import {t} from './i18n';
import {Checkbox,Text} from '@fluentui/react-components';
import type {Row} from './api';
export const bindingTypes=[['light_tank','轻型坦克','light_tank_chassis'],['tank','中型坦克','medium_tank_chassis'],['modern_tank','现代坦克','modern_tank_chassis'],['infantry','步兵','infantry_equipment'],['helicopter','直升机','helicopter_equipment']] as const;
export default function EquipmentBindings({value,onChange}:{value:Row[];onChange:(value:Row[])=>void}){
 return <div className="asset-fields"><Text weight="semibold">{t("装备绑定")}{" "}<code>equipment_bindings</code></Text><Text size={200}>{t("共用一个外观资源组。第一项为主要游戏定位；每个类型生成自己的装备定义。")}</Text>{bindingTypes.map(([route,label,archetype])=><Checkbox key={route} label={<span>{t(label)} <code>{archetype}</code></span>} checked={value.some(b=>b.route===route)} onChange={(_,d)=>onChange(d.checked?[...value,{route}]:value.filter(b=>b.route!==route))}/>)}</div>;
}
