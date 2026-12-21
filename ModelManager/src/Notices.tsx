import {localizeMessage, t} from './i18n';
import {useEffect,useState} from 'react';
import {Button,Toaster,Toast,ToastTitle,ToastBody,ToastTrigger,useToastController,useId} from '@fluentui/react-components';
import {Dismiss20Regular} from '@fluentui/react-icons';
export function useNoticeState(intent:'success'|'error'){
 const [value,setValue]=useState('');
 return [value,(text:string)=>{setValue(text);if(text)window.dispatchEvent(new CustomEvent('hio4-notice',{detail:{text,intent}}));}] as const;
}
export default function Notices(){const id=useId('notices');const {dispatchToast}=useToastController(id);
 useEffect(()=>{const listener=(event:Event)=>{const {text,intent}=(event as CustomEvent).detail;dispatchToast(<Toast><ToastTitle action={<ToastTrigger><Button appearance="transparent" size="small" icon={<Dismiss20Regular/>} aria-label={t("关闭通知")}/></ToastTrigger>}>{intent==='error'?t("操作失败"):t("操作完成")}</ToastTitle><ToastBody>{localizeMessage(text)}</ToastBody></Toast>,{intent,timeout:intent==='error'?10000:4500});};window.addEventListener('hio4-notice',listener);return()=>window.removeEventListener('hio4-notice',listener);},[dispatchToast]);
 return <Toaster toasterId={id} position="bottom-end" pauseOnHover pauseOnWindowBlur limit={4}/>;
}
