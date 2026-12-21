import {t} from './i18n';
import LevelLabel from './LevelLabel';
import type {ReactNode} from 'react';
import ListPanel from './ListPanel';
import {Button,Input,Text} from '@fluentui/react-components';
import {Add20Regular,Search20Regular} from '@fluentui/react-icons';
export default function PositionHeader({host,title,description,search,onSearch,onAdd,onAddLink,children}:{host?:ReactNode;children:ReactNode;title:string;description:string;search:string;onSearch:(s:string)=>void;onAdd:()=>void;onAddLink?:()=>void}){
 return <><div className="pagehead"><div><Text size={700} weight="semibold">{title}</Text><p><LevelLabel name={t("装备类别")} level="I"/> → <LevelLabel name={t("装备系列")} level="II"/> → <LevelLabel name={t("具体定位")} level="III"/>{t("。 ")}{description}</p></div><div className="actions position-actions"><Button icon={<Add20Regular/>} onClick={onAdd}>{t("新增定位")}</Button>{onAddLink&&<Button icon={<Add20Regular/>} onClick={onAddLink}>{t("新增链路")}</Button>}</div></div>{host&&<section className="card position-host">{host}</section>}<ListPanel header={<Input className="position-search" aria-label={t("查找定位")} contentBefore={<Search20Regular/>} placeholder={t("查找缩写、名称或分类")} value={search} onChange={(_,d)=>onSearch(d.value)}/>}>{children}</ListPanel></>;
}
