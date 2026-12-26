"""Country-specific public keys for explicitly selected manual DDS artwork."""
import re
from hio4_defaults import production_key


def defaults(state,rows,recipients,enhanced):
    controls=state['project'].get('plugin_controls',{})
    if enhanced and controls.get('multi027') and not controls.get('provide_defaults',True):
        return {}
    choices={i['resource_uid']:i for i in state['icons'] if i.get('resource_uid')
             and i.get('auto_binding') is False and i.get('enabled',True) and not i.get('deleted')
             and any(i.get(k) for k in ('technology_icon','default_for_chassis','derived_icon'))}
    result={}
    if not choices:return result
    derived_owners={}
    for row in rows:
        item=choices.get(row.get('icon_resource_uid'))
        if not item or row.get('inherited_from') or row['export_mode'] not in ('managed','native'):continue
        rule=row['rule']
        tag=item.get('game_tag','')
        if tag not in recipients(rule) or not re.fullmatch('[A-Z][A-Z0-9]{2}',tag) or tag=='GEN':continue
        if any(rule.get(k,'').strip() for k in ('limit','ideologies','cultures','sub_units','native_icons')):continue
        if row['icon']!=item['relative_path'].replace(chr(92),'/'):continue
        for flag,token in [('technology_icon',row.get('technology')),('default_for_chassis',row['equipment']),
                           ('derived_icon',item.get('derived_key'))]:
            if not item.get(flag):continue
            if not token or not re.fullmatch('[a-zA-Z0-9_]{1,150}',token):
                raise ValueError(row['equipment']+' 的手选 DDS 缺少有效的科技或派生设计键，请重新设置图标用途')
            if flag=='derived_icon' and token in (row.get('technology'),row['equipment']):
                raise ValueError('派生设计键不能与科技或装备键相同 '+token)
            key=production_key(tag,token)
            if flag=='derived_icon' and derived_owners.setdefault(key,row['equipment'])!=row['equipment']:
                raise ValueError('派生设计键关联了不同装备 '+key)
            if result.setdefault(key,row['icon'])!=row['icon']:
                raise ValueError(key+' 指定了不同的默认图标，请只保留一张')
    return result
