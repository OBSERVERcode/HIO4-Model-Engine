import LoadingRing from './LoadingRing';
import {useState} from 'react';
import {Button,Field,Input,Text} from '@fluentui/react-components';
import {bridge,type Row} from './api';
import {t} from './i18n';
import {realityRoleLabel} from './realityRoles';

export default function RoleReview({roles,onSelect}:{roles:Row[];onSelect:(id:string)=>void}){
 const [label,setLabel]=useState(''),[key,setKey]=useState(''),[busy,setBusy]=useState(false);
 const [answer,setAnswer]=useState<Row>(),[error,setError]=useState('');
 const selected=roles.find(r=>r.id===answer?.candidate_id);
 async function review(){
  setError('');setAnswer(undefined);setBusy(true);
  try{
   setAnswer(await bridge('game_label_review',{label:label.trim(),api_key:key,
     candidates:roles.map(r=>({id:r.id,name:realityRoleLabel(r)}))}));
  }catch(e){setError(String(e));}finally{setBusy(false);}
 }
 return <details>
  <summary>{t('AI 复核分类标签')}</summary>
  <div className="asset-fields">
   <Text size={200}>{t('使用已启用的 AI 接口。仅发送填写的游戏分类标签和候选分类，不发送模型、路径或贴图。')}</Text>
   <Field label={t('游戏分类标签')}><Input value={label} maxLength={100} disabled={busy}
     onChange={(_,d)=>{setLabel(d.value);setAnswer(undefined);}}/></Field>
   <Field label={t('API 密钥（仅本次会话）')}><Input type="password" autoComplete="off" disabled={busy}
     value={key} onChange={(_,d)=>setKey(d.value)}/></Field>
   <Button disabled={busy||!label.trim()} onClick={review}>{busy&&<LoadingRing/>}{t('请求复核')}</Button>
   {error&&<Text role="alert">{error}</Text>}
   {answer&&<Text>{answer.reason} {answer.uncertainty}</Text>}
   {selected&&<Button onClick={()=>{onSelect(selected.id);setAnswer(undefined);}}>{t('采用建议')} · {realityRoleLabel(selected)}</Button>}
  </div>
 </details>;
}
