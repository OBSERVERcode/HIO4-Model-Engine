"""Read-only preview of deployed defaults by technology and country."""
from collections import defaultdict
from hio4_tier_plan import project_plan,entries as tier_entries

def production_key(tag,equipment):
    prefix='' if tag in ('default','GEN') else tag+'_'
    return f'GFX_{prefix}{equipment}_medium'

def preview(state):
    models={m['model_uid']:m for m in state['models'] if m.get('enabled') and not m.get('deleted')}
    icons=defaultdict(list)
    for i in state['icons']:
        if i.get('enabled',True) and not i.get('deleted') and i.get('add_to_pool',True):icons[i.get('model_uid')].append(i)
    rows=defaultdict(list)
    for (uid,tag,role),pick in tier_entries(project_plan(state)):
        m=models.get(uid)
        eq=pick.get('equipment')
        if not m or not eq or not m.get('preferred_default'):continue
        items=[i for i in icons[uid] if i.get('game_tag') in (None,'',tag) and
               (i.get('equipment')==eq or i.get('archetype')==role)]
        icon=min(items,key=lambda i:(i.get('auto_binding') is not False,not i.get('prefer_pool_icon'),
                                   i.get('equipment')!=eq,i.get('game_tag')!=tag,not i.get('default_for_chassis'),i['icon_uid']),default={})
        rows[eq].append(dict(uid=uid,tag=tag,name=m.get('name_zh') or m.get('name_en'),
                             icon=icon.get('relative_path',''),gfx=production_key(tag,eq)))
    return {k:dict(targets=sorted(v,key=lambda r:r['tag']),conflict=len(v)!=len({r['tag'] for r in v})) for k,v in rows.items()}
