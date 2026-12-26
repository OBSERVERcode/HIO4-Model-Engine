import {useState,type ComponentProps} from 'react';
import {t} from './i18n';

export default function LoadingRing(){
 return <i className="loading-ring" role="progressbar" aria-label={t('加载中')}/>;
}

function ImageRequest({onLoad,onError,...props}:ComponentProps<'img'>){
 const [pending,setPending]=useState(true);
 return <>
  {pending&&<LoadingRing/>}
  <img {...props} style={pending?{display:'none'}:props.style}
    onLoad={event=>{setPending(false);onLoad?.(event)}}
    onError={event=>{setPending(false);onError?.(event)}}/>
 </>;
}
export function LoadingImage(props:ComponentProps<'img'>){
 return <ImageRequest key={props.src} {...props}/>;
}
