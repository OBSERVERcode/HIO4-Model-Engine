import LoadingRing from './LoadingRing';
import {bridge} from './api';
import {useState,useRef} from 'react';
import {Button, Checkbox, Field, Input} from '@fluentui/react-components';
import type {Row} from './api';
import {t} from './i18n';
import PathField from './PathField';
import Select from './SearchSelect';

export const importDefaults = {
  designer_scope: 'selected', blank_designer: false, joint_medium_mask: false, joint_medium_tag: 'USA',
  package_mode: 'patch', shield_game_models: false, shield_game_icons: false, shield_shared: true, add_icons: true,
  method: 'auxiliary', trigger: 'technology', event_timing: 'startup',
  add_models: true, shield_host: false, shield_icons: false, name_language:'auto', name_format:'[{year}] {name}',
  debug_names: false, host_kind: 'vanilla', host_path: '',
};

import {hostName,extended,hostProfiles as profiles} from './hostCatalog';

// Paths, chain settings and masks belong to the target. Naming is project-wide.
function selectProfile(value: Row, profile: typeof profiles[number]):Row {
  const {name_language,name_format,debug_names,...options}=importDefaults;
  const previous = Object.fromEntries(Object.keys(options).map(k=>[k,value[k]??(options as Row)[k]]));
  const saved = {...value.host_profiles,[previous.host_kind]:previous};
  return {...options,shield_host:profile.shield,shield_icons:profile.shield,
    ...saved[profile.id],host_kind:profile.id,host_profiles:saved};
}

type HostProps = {value: Row; onChange: (patch: Row) => void; disabled?: boolean};
export function HostButtons({value,onChange,disabled}:HostProps){
  return <div className="host-buttons" role="group" aria-label={t('适配目标')}>
    <span>{t('适配目标')}</span>
    {profiles.map(profile=>{
      const selected=(value.host_kind||'vanilla')===profile.id;
      return <Button key={profile.id} data-host={profile.id} aria-pressed={selected}
        disabled={disabled} appearance={selected?'primary':'secondary'}
        onClick={()=>{if(!selected)onChange(selectProfile(value,profile))}}>{t(profile.label)}</Button>;
    })}
  </div>;
}

export function HostSelection({value,onChange,pathsOnly}:HostProps & {pathsOnly?:boolean}) {
  const [hint,setHint]=useState<string|null>('');
  const label=hostName(value.host_kind);
  const pending=useRef(0);
  async function find(){
    const request=++pending.current;
    setHint(null);
    try{
      const answer=await bridge<{path:string}>('find_'+value.host_kind);
      if(request!==pending.current)return;
      if(answer.path)onChange({host_path:answer.path});
      setHint(answer.path?t('已找到 {0}',label):t('未找到 {0}，请手动选择目录',label));
    }catch(e){if(request===pending.current)setHint(String(e));}
  }
  return <>
    {!pathsOnly&&<HostButtons value={value} onChange={patch=>{pending.current++;setHint('');onChange(patch)}}/>}
    {value.host_kind !== 'vanilla' && value.host_kind && <PathField directory label={t('宿主 Mod 根目录')}
      required={value.host_kind === 'custom'} value={value.host_path==='@utt'?'':value.host_path||''} onChange={next => {pending.current++;setHint('');onChange({host_path: next});}}/>}
    {(extended[value.host_kind]||value.host_kind==='kr')&&<div className="actions"><Button data-find-kr={value.host_kind==='kr'||undefined} onClick={find}>{t('自动查找 {0}',label)}</Button><small role="status">{hint??<LoadingRing/>}</small></div>}
    {value.host_kind==='utt'&&<div className="actions"><Button data-find-utt onClick={find}>{t("自动查找 UTT")}</Button><small role="status">{hint??<LoadingRing/>}</small></div>}
  </>;
}

