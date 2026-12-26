import LoadingRing from './LoadingRing';
import {useState} from 'react';
import {Button, Field, Input, Select} from '@fluentui/react-components';
import {bridge, type Row} from './api';
import {t} from './i18n';

export default function GameLibrary({root,icon=false,onPick,disabled=false}:{
  root:string; icon?:boolean; onPick:(item:Row)=>void; disabled?:boolean
}) {
  const [kind,setKind]=useState(icon?'icon':'entity');
  const [search,setSearch]=useState('');
  const [busy,setBusy]=useState(false);
  const [err,setErr]=useState('');
  const [data,setData]=useState<Row>();
  async function load(refresh=false){
    setBusy(true);setErr('');setData(undefined);
    try { setData(await bridge<Row>('asset_game_library',{game_root:root,kind,search,refresh})); }
    catch(e){setErr(String(e));}finally{setBusy(false);}
  }
  return <details>
    <summary>{t('原版与 DLC 资源库')}</summary>
    <small>{t('使用本机安装路径。更新游戏后请重建索引。已安装不代表已启用。')}</small>
    <Field label={t('资源类型')}>
      <Select disabled={busy} value={kind} onChange={(_,d)=>{setKind(d.value);setData(undefined);}}>
        {(icon?['icon','dds']:['entity','mesh','asset','gfx','anim','icon','dds','tga']).map(k=><option key={k} value={k}>{k}</option>)}
      </Select>
    </Field>
    <Input disabled={busy} value={search} placeholder={t('名称、路径或 DLC 编号')} onChange={(_,d)=>setSearch(d.value)}
      onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();void load();}}}/>
    <div className="actions">
      <Button disabled={busy||disabled} onClick={()=>void load()}>{busy&&<LoadingRing/>}{busy?t('正在检索'):t('检索本机资源')}</Button>
      <Button disabled={busy||disabled} onClick={()=>void load(true)}>{t('重建本机索引')}</Button>
    </div>
    {err&&<p className="validation">{err}</p>}
    {data&&<>
      <small>{t('命中 {0} 条，最多显示 80 条。声明解析异常 {1}，压缩包 {2}。',data.count,data.issues.length,data.archives.length)}</small>
      {(data.issues.length>0||data.archives.length>0)&&<details><summary>{t('索引提示')}</summary>
        {[...data.issues.map((x:string[])=>x.join(' / ')),...data.archives].map((x,i)=><div style={{overflowWrap:'anywhere'}} key={i}>{x}</div>)}
      </details>}
      <div style={{maxHeight:280,overflow:'auto'}}>
        {data.rows.map((item:Row,i:number)=><div key={i} style={{padding:'8px 0',borderBottom:'1px solid #8885',overflowWrap:'anywhere',userSelect:'text'}}>
          <strong>{item.entity||item.relative.split('/').pop()}</strong>
          <div><small>{item.path}</small></div>
          {!item.available?<small>{t('本机未找到文件')}</small>:(icon||item.kind==='entity')&&
            <Button size="small" disabled={busy||disabled} onClick={()=>onPick(item)}>{icon?t('使用此图标'):t('选择实体')}</Button>}
        </div>)}
      </div>
    </>}
  </details>;
}
