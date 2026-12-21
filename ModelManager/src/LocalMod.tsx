import {useEffect,useState,useRef} from 'react';
import {Button} from '@fluentui/react-components';
import {useUiLanguage} from './i18n';
import {useProjectBridge,type Row} from './api';

export function LocalMod({revision,disabled,exported}:{revision:number;disabled:boolean;exported?:string}){
 const en=useUiLanguage()==='en';
 const bridge=useProjectBridge();
 const [item,setItem]=useState<Row>();
 const [pending,setPending]=useState('');
 const [confirm,setConfirm]=useState(false);
 const [error,setError]=useState('');
 const [message,setMessage]=useState('');
 const serial=useRef(0);
 async function act(operation='status'){
  const ticket=++serial.current;
  setPending(operation);setError('');setConfirm(false);setMessage('');
  try{
   const next=await bridge<Row>('local_mod',{operation,revision,path:item?.path,registeredPath:item?.registeredPath});
   if(ticket!==serial.current)return;
   setItem(next);
   if(operation==='register')setMessage(en?'Registered. Restart the launcher and enable this Mod after its dependencies.':'已注册。重新打开启动器，在播放集中将本作品排在依赖之后并启用。');
   if(operation==='uninstall')setMessage(en?'Registration removed. Refresh the launcher.':'已移除本地注册。重新打开启动器以刷新列表。');
  }catch(e){if(ticket===serial.current)setError(e instanceof Error?e.message:String(e))}
  finally{if(ticket===serial.current)setPending('')}
 }
 useEffect(()=>{
  void act();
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
   <span data-local-status>{item?status:(pending?(en?'Checking…':'核对中…'):'')}</span>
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
  {message&&<span role="status">{message}</span>}
  {error&&<span role="alert">{error}</span>}
 </section>;
}

