import {t} from './i18n';

export const hostMarkText=['宿主变更','当前宿主新增或调整了该游戏定位。'];
export function HostBadge({label}:{label?:string}){
 if(!label)return null;
 const title=label+' · '+t(hostMarkText[1]);
 return <span className="position-host-badge" title={title} role="img" aria-label={title}/>;
}
