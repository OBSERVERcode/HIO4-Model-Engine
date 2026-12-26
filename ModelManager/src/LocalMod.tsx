import LoadingRing from './LoadingRing';
import {useEffect,useState,useRef} from 'react';
import {Button} from '@fluentui/react-components';
import {useUiLanguage} from './i18n';
import {useProjectBridge,type Row} from './api';

function bytes(n:number){
 const unit=n>=1073741824?'GiB':n>=1048576?'MiB':'KiB';
 return (n/(unit==='GiB'?1073741824:unit==='MiB'?1048576:1024)).toFixed(1)+' '+unit;
}

export function LocalMod({revision,disabled,exported,onBusy,onRestore}:{
 revision:number;disabled:boolean;exported?:string;onBusy:(busy:boolean)=>void;onRestore:()=>void;
}){
 const en=useUiLanguage()==='en';
 const bridge=useProjectBridge();
 const [item,setItem]=useState<Row>();
 const [pending,setPending]=useState('');
 const [confirm,setConfirm]=useState(false);
 const [error,setError]=useState('');
 const [message,setMessage]=useState('');
 const serial=useRef(0);
 const rows:Row[]=item?.history?.rows??[];
 const pinned=rows.filter(row=>row.locked).length;
 const [unlock,setUnlock]=useState<number>();
 async function act(operation='status',number?:number){
  const editing=['restore','lock','unlock'].includes(operation);
  if(editing)onBusy(true);
  setUnlock(undefined);
  const ticket=++serial.current;
  setPending(operation);setError('');setConfirm(false);setMessage('');
  try{
   const next=await bridge<Row>('local_mod',{
    operation,revision,path:item?.path,registeredPath:item?.registeredPath,
    key:item?.key,head:rows[0]?.id,number
   });
   if(ticket!==serial.current)return;
   setItem(next);
   if(operation==='restore'){
    onRestore();
    setMessage(en?'Restored #'+number+'. The previous export is available in history.':'已回退到 #'+number+'，回退前的版本已保留在历史中。');
   }
   if(operation==='register')setMessage(en?'Registered. Restart the launcher and enable this Mod after its dependencies.':'已注册。重新打开启动器，在播放集中将本作品排在依赖之后并启用。');
   if(operation==='uninstall')setMessage(en?'Registration removed. Refresh the launcher.':'已移除本地注册。重新打开启动器以刷新列表。');
  }catch(e){if(ticket===serial.current)setError(e instanceof Error?e.message:String(e))}
  finally{if(editing)onBusy(false);if(ticket===serial.current)setPending('')}
 }
 useEffect(()=>{
  if(exported||!item)void act();
  return ()=>{serial.current++};
 },[bridge,revision,exported]);
 const locked=disabled||!!pending;
 const status=item?.conflict?(en?'External registration':'同名注册受保护'):
  item?.current?(en?'Current export registered':'已注册当前导出'):
  item?.registered?(en?'Earlier registration':'已注册其他导出'):
  (en?'Not registered':'未注册');
 return <section className="local-mod" data-local-mod>
  <div className="export-tools">
   <strong>{en?'Local Mod':'本地 Mod'}</strong>
   <span data-local-status>{pending&&<LoadingRing/>} {item?status:(pending?(en?'Checking…':'核对中…'):'')}</span>
   {item&&<span>{item.enabled?(en?'In enabled list':'在启用列表中'):(en?'Not in enabled list':'未列入启用列表')}</span>}
   <Button size="small" appearance="subtle" disabled={locked} onClick={()=>act()}>{en?'Refresh':'刷新'}</Button>
  </div>
  {item?.path?<div className="local-path">{en?'Latest export':'最近导出'} · {item.name}{exported!==item.path&&<code data-local-path>{item.path}</code>}</div>:
   item&&<span>{en?'No export found for this project.':'尚未找到当前项目的导出。'}</span>}
  {item?.registered&&!item.current&&<div className="local-path">{en?'Registered folder':'注册来源'}<code>{item.registeredPath}</code></div>}
  <div className="export-tools">
   <Button data-open-export disabled={locked||!item?.path} onClick={()=>act('open')}>{en?'Open export folder':'打开导出目录'}</Button>
   <Button data-register-mod appearance="primary" disabled={locked||!item?.path||!!item?.current||!!item?.conflict} onClick={()=>act('register')}>
    {item?.registered&&!item?.current?(en?'Update registration':'更新注册'):(en?'Register Mod':'注册 Mod')}
   </Button>
   <Button data-uninstall-mod disabled={locked||!item?.registered} onClick={()=>setConfirm(true)}>{en?'Uninstall Mod':'卸载 Mod'}</Button>
  </div>
  {confirm?<div className="export-tools" role="alert">
   <span>{en?'Remove only this local descriptor?':'仅移除本地注册文件？'} {item?.descriptor}</span>
   <Button data-confirm-uninstall disabled={locked} onClick={()=>act('uninstall')}>{en?'Confirm removal':'确认卸载'}</Button>
   <Button disabled={locked} onClick={()=>setConfirm(false)}>{en?'Cancel':'取消'}</Button>
  </div>:<small>{item?.conflict?(en?'Another descriptor exists and will be preserved.':'已有同名或外部更改的描述文件，管理器将保留它。'):
   (en?'Registration links the export folder. Keep it in place. Uninstall keeps the export, project and shared plugin.':'注册直接引用导出目录，请勿移动。卸载保留导出文件、项目和通用插件。')}</small>}
  {rows.length>0&&<div className="export-history" data-export-history>
   <div className="history-heading">
    <strong>{en?'Export history':'导出历史'}</strong>
    <small>{en?'Saved versions':'历史版本'} {rows.length-1} · {en?'Locked':'已锁定'} {pinned}
     {item?.history.stored>0&&<> · {en?'Unique data':'去重后数据'} {bytes(item?.history.stored)}</>}</small>
   </div>
   <small>{en?'Keep 3 previous versions plus locked copies. Restore replaces all output files, including manual edits. Project settings stay unchanged.':'自动保留最近 3 个旧版，锁定版另存。回退会替换导出目录中的手动改动，项目设置保持不变。'}</small>
   <div className="export-history-list">
    {rows.map((row,i)=>{
     const expires=i>0&&row.locked&&rows.slice(1,i).filter(r=>!r.locked).length>=item?.history.keep;
     return <div className="export-revision" key={row.id} data-export-revision={row.id}>
      <div>
       <div className="revision-title">
        {!i&&<b>{en?'Current':'当前'}</b>}
        {!!row.locked&&<b>{en?'Locked':'已锁定'}</b>}
        <span>{row.id?'#'+row.id+' · ':''}{row.name}{row.version?' · v'+row.version:''}</span>
       </div>
       <small>{row.created.replace('T',' ')}{row.size!=null?' · '+bytes(row.size):''}
        {row.restored?(en?' · Restored from #':' · 回退自 #')+row.restored:''}</small>
      </div>
      <div className="revision-actions">
       <Button data-lock-export={row.id} size="small" disabled={locked} aria-pressed={!!row.locked}
        onClick={()=>expires?setUnlock(row.id):act(row.locked?'unlock':'lock',row.id)}>
        {row.locked?(en?'Unlock':'解锁'):(en?'Lock':'锁定')}</Button>
       {i>0&&<Button data-restore-export={row.id} size="small" disabled={locked} onClick={()=>act('restore',row.id)}>
         {en?'Restore':'一键回退'}</Button>}
      </div>
      {unlock===row.id&&<div className="revision-expiry" role="alert">
       {en?'Unlocking removes this older version immediately.':'此版已超出最近 3 版，解锁后会立即清理。'}
       <Button size="small" disabled={locked} onClick={()=>act('unlock',row.id)}>{en?'Unlock and remove':'解锁并清理'}</Button>
       <Button size="small" disabled={locked} onClick={()=>setUnlock(undefined)}>{en?'Cancel':'取消'}</Button>
      </div>}
     </div>;
    })}
   </div>
  </div>}
  {['restore','lock','unlock'].includes(pending)&&<span role="status">{pending==='restore'?(en?'Checking and restoring…':'正在校验并回退…'):(en?'Updating history…':'正在更新历史…')}</span>}
  {item?.warnings?.map((w:string)=><span key={w} role="alert">{w}</span>)}
  {message&&<span role="status">{message}</span>}
  {error&&<span role="alert">{error}</span>}
 </section>;
}

