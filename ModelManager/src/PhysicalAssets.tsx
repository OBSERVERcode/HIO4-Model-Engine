import {localizeMessage, t} from './i18n';
import {Button,Text} from '@fluentui/react-components';
import type {Snapshot} from './api';
export default function PhysicalAssets({snapshot,onAdd,onPreview}:{snapshot:Snapshot;onAdd:()=>void;onPreview:(uid:string)=>void}){
 const types:Record<string,string>={mesh:'游戏网格',preview_mesh:'预览网格',texture:'贴图',image:'图标/图片',animation:'动画',entity:'实体声明',mesh_definition:'网格声明',material:'材质',preview_buffer:'交换格式数据'};
 return <><div className="pagehead"><div><Text size={700} weight="semibold">{t("物理模型")}</Text><p>{t("按资源组、文件类型管理；原始来源保存为独立副本。")}</p></div><Button appearance="primary" onClick={onAdd}>{t("导入物理模型")}</Button></div>{snapshot.state.sources.map(s=><details className="route-level" key={s.source_uid}><summary>□ {s.name} · {s.usage||t("来源资源")}</summary>{(s.import_warnings||[]).map((w:string)=><p key={w}>{localizeMessage(w)}</p>)}{Object.entries(types).map(([type,label])=>{const rows=snapshot.state.resources.filter(r=>r.source_uid===s.source_uid&&r.file_type===type);return rows.length>0&&<details className="route-level" key={type}><summary>{t(label)}（{rows.length}）</summary>{rows.map(r=><div className="library-row" key={r.resource_uid}><span>{r.relative_path.split('/').pop()}</span><Button onClick={()=>onPreview(r.resource_uid)}>{t("预览 / 查看")}</Button></div>)}</details>})}</details>)}</>;
}
