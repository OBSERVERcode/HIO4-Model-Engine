"""Validate custom country metadata; official identities remain immutable."""
import base64
import hashlib
import json
import re
import uuid
from pathlib import Path

def home_tags(state):
    """Map a family to its home recipient, including remapped country codes."""
    tags = {c['country_uid']: c.get('game_tag') or c['source_tag']
            for c in state['countries'] if c['source_tag'] != 'GEN'}
    return {f['family_uid']: tags.get(f['country_uid'])
             for f in state['families'] if not f.get('deleted')}


def ensure_source_recipients(state):
    """Materialize home use on full project snapshots, never on filtered export views."""
    if state['project'].get('project_kind') == 'batch':
        return
    homes = home_tags(state)
    rows = state['deployments']
    assigned = {(r['model_uid'], r['game_tag']): r for r in rows if not r.get('deleted')}
    used = {r['binding_uid'] for r in rows}
    for m in state['models']:
        if not m.get('enabled') or m.get('deleted') or (m.get('registration_record') or {}).get('类别') == '海军通用池':
            continue
        tag = homes.get(m['family_uid'])
        if not tag or tag == 'GEN':
            continue
        uid = m['model_uid']
        row = assigned.get((uid, tag))
        if row is None:
            # Repeated read-only opens of a legacy project must agree, including
            # when a deleted relationship still owns an earlier binding ID.
            seed = f'hio4/home/{uid}/{tag}'
            while True:
                digest = hashlib.sha256(seed.encode()).digest()
                binding = str(uuid.UUID(bytes=digest[:16], version=4))
                if binding not in used:
                    break
                seed = binding
            used.add(binding)
            rows.append(dict(binding_uid=binding, model_uid=uid, game_tag=tag, enabled=True))
        else:
            row['enabled'] = True
            if (row.get('cross') or {}).get('enabled') is False:
                row['cross'].pop('enabled')


def apply_source_changes(state):
    """Consume editor drafts before numbering. Recipients and import evidence are independent."""
    import copy
    moves=[(m,m.pop('_sourceChange')) for m in state['models'] if '_sourceChange' in m]
    if not moves:return
    countries={c['source_tag']:c['country_uid'] for c in state['countries']}
    families={f['family_uid']:f for f in state['families'] if not f.get('deleted')}
    touched=set()
    for m,change in moves:
        fid=m['family_uid']
        family=families.get(fid)
        target=countries.get(change.get('tag'))
        if not target or not family or m.get('deleted') or change.get('scope') not in ('model','family'):
            raise ValueError('来源国家或型号家族无效')
        if family['country_uid']==target:continue
        if fid in touched:raise ValueError('请逐个保存同一家族的来源国家修改')
        touched.add(fid)
        others=[r for r in state['models'] if r is not m and r['family_uid']==fid and not r.get('deleted')]
        if others and change['scope']=='model':
            # Keep the old family and its name for the remaining variants, even when its base moves.
            new_id=change.get('new_family_uid')
            if not new_id or new_id in families:raise ValueError('新家族标识无效')
            family=copy.deepcopy(family)
            family.update(family_uid=new_id,origin_family_uid=new_id)
            state['families'].append(family)
            families[new_id]=family
            m.update(family_uid=new_id,is_base=True)
            for icon in state.get('icons',[]):
                if icon.get('model_uid')==m['model_uid']:icon['family_uid']=new_id
        family['country_uid']=target
        peers=[f for f in families.values() if f is not family and f['country_uid']==target
               and f['major_class']==family['major_class'] and f['subrange']==family['subrange']
               and f.get('numbering_member',True)]
        # As in saved_merge, plugin bindings use UUIDs when the legacy block is full.
        if state['project'].get('export_mode')=='plugin' and (family.get('numbering_member',True) or family.pop('origin_overflow',False)):
            from hio4_numbering import ranges
            lo,hi=ranges(state).get(family['major_class'],{}).get(family['subrange'],(0,-1))
            if hi>=lo:
                family['numbering_member']=len(peers)<(hi-lo+1)//10
                if not family['numbering_member']:family['origin_overflow']=True
        family['sort_mode']=peers[0].get('sort_mode','auto') if peers else 'auto'
        family.pop('manual_order',None)
        if family['sort_mode']=='manual':
            family['manual_order']=max(f.get('manual_order',10**9) for f in peers)+1


def validate_country_catalog(before, after):
    official=json.loads((Path(__file__).resolve().parents[1]/'src/countryNames.json').read_text('utf-8'))
    seen=set()
    for row in after['project'].get('custom_countries',[]):
        tag=row.get('tag','')
        if not re.fullmatch(r'[A-Z][A-Z0-9]{2}',tag) or re.fullmatch(r'D\d{2}',tag):
            raise ValueError('国家 TAG 无效或属于动态国家保留范围')
        if tag in official or tag in seen:
            raise ValueError('不能覆盖原版国家或重复的国家 TAG')
        seen.add(tag)
        if not all(str(row.get(k,'')).strip() for k in ('zh','en','source_mod')):
            raise ValueError('Mod 国家需要中英文名称及来源 Mod')
        image=row.get('image','')
        if not re.fullmatch(r'data:image/(png|jpeg|webp);base64,[A-Za-z0-9+/=]+',image):
            raise ValueError('Mod 国旗必须为内嵌 PNG、JPEG 或 WebP')
        raw=base64.b64decode(image.split(',',1)[1],validate=True)
        if not raw or len(raw)>2*1024*1024:
            raise ValueError('国旗文件大小无效')
    previous={c['country_uid']:c for c in before['countries']}
    for row in after['countries']:
        old=previous.get(row['country_uid'])
        if old and old['source_tag'] in official and any(row.get(k)!=old.get(k) for k in ('source_tag','game_tag')):
            raise ValueError('原版国家 TAG 已锁定')
    after['countries'].sort(key=lambda c:c['source_tag'])
