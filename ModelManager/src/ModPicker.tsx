import LoadingRing from './LoadingRing';
import {useRef,useState} from 'react';
import {Button} from '@fluentui/react-components';
import {clone,type State,type Row} from './api';
import {t} from './i18n';
import {HostSelection,importDefaults} from './ModelImportSettings';
import PathField from './PathField';
import vanilla from '../shared/vanilla_positions.json';
import {extended} from './hostCatalog';
import kr from '../shared/kr_positions.json';
import catalog from '../shared/utt_positions.json';

export function ModPicker({state,save}:{state:State;save:(next:State)=>Promise<void>}){
 const dialog=useRef<HTMLDialogElement>(null);
 const [settings,setSettings]=useState<Row>({});
 const [game,setGame]=useState('');
 const [error,setError]=useState('');
 const [busy,setBusy]=useState(false);
 const host=state.project.model_import||importDefaults;
 const utt=host.host_kind==='utt';
 const missing=(extended[host.host_kind]||host.host_kind==='kr')?!host.host_path:utt&&(!host.host_path||host.host_path==='@utt');
 const extra=extended[settings.host_kind];
 const positions:Record<string,Row>=extra?{...vanilla,...extra.positions}:settings.host_kind==='kr'?{...vanilla,...kr}:settings.host_kind==='utt'?{...vanilla,...catalog}:vanilla;
 const open=()=>{
   setSettings({...importDefaults,...host,host_path:missing?'':host.host_path});
   setGame(state.project.game_root||'');setError('');dialog.current?.showModal();
 };
 const apply=async()=>{
   setBusy(true);setError('');
   try{
     const next=clone(state);
     next.project.game_root=game.trim();
     next.project.model_import={...settings,host_path:settings.host_path?.trim()||''};
     await save(next);
     dialog.current?.close();
   }catch(e){setError(String(e));}finally{setBusy(false);}
 };
 return <>
  <Button data-mod-picker onClick={open}>{t('选择 Mod 依赖')} · {extended[host.host_kind]?.badge||(host.host_kind==='kr'?'Kaiserreich (KR)':utt?'UTTNH 3.0':host.host_kind==='custom'?t('其他 Mod'):t('游戏原版'))}{missing?' · '+t('未连接'):''}</Button>
  <dialog ref={dialog} className="mod-picker" aria-label={t('选择 Mod 依赖')}>
   <div className="mod-form">
    <strong>{t('选择 Mod 依赖')}</strong>
    <HostSelection value={settings} onChange={patch=>{setSettings({...settings,...patch});setError('');}}/>
    <small>{t('内置游戏定位与科技链路')} · {Object.keys(positions).length} {t('装备族')} / {Object.values(positions).reduce((n,r)=>n+r.tiers.length,0)} {t('档位')}</small>
    {extra&&<small>{extra.label} · {t('创意工坊')} {extra.workshop}</small>}
    {settings.host_kind==='kr'&&<small>{t('选择创意工坊 1521695605 目录以读取 KR 资源。未连接时可浏览内置链路。')}</small>}
    {settings.host_kind==='utt'&&<>
     <small>{t('请选择 Steam 创意工坊目录下的 3413890094 文件夹。未连接时可浏览分类，模型和图标不可用。')}</small>
    </>}
    {settings.host_kind==='vanilla'&&state.project.utt_assignment_version===2&&<small>{t('原版科技较少，多个年份可能映射到同一底盘。发布本目录请切回 UTTNH 3.0。')}</small>}
    <PathField directory label={t('游戏根目录')} value={game} onChange={setGame}/>
    {error&&<div role="alert" className="preview-error">{error}</div>}
    <div className="actions"><Button disabled={busy} onClick={()=>dialog.current?.close()}>{t('取消')}</Button>
     <Button appearance="primary" data-save-mod disabled={busy||(settings.host_kind==='custom'&&!settings.host_path)} onClick={apply}>{busy&&<LoadingRing/>}{t('保存')}</Button></div>
   </div>
  </dialog>
 </>;
}

