"""Cascade project records only; never remove shared physical files or country definitions."""
import copy,json
from pathlib import Path

def cascade(state,scope):
    s=copy.deepcopy(state);p=s['project'];kind=scope['kind'];ident=scope['id'];major=scope.get('major');mode=scope.get('mode','game')
    if kind=='major' and ident in list('IVTAHS'):raise ValueError('内置装备类别不能删除')
    if kind not in ('country','major','middle','route','reality'):raise ValueError('删除范围无效')
    roles=json.loads((Path(__file__).resolve().parents[1]/'shared/reality_catalog.json').read_text('utf8'))+p.get('reality_catalog',[])
    roles=[{**r,**p.get('reality_position_overrides',{}).get(r['id'],{})} for r in roles]
    role_ids={r['id'] for r in roles if (kind=='reality' and r['id']==ident) or (kind=='major' and r.get('major')==ident) or (kind=='middle' and mode=='reality' and r.get('major')==major and r.get('group')==ident)}
    target=next((r for r in s['routes'] if r['route_uid']==ident),{})
    route_ids={r['route_uid'] for r in s['routes'] if (kind=='route' and (r['route_uid']==ident or target.get('official_catalog_key') and r.get('official_catalog_key') and r.get('archetype')==target.get('archetype'))) or (kind=='major' and r.get('major_class')==ident) or (kind=='middle' and mode=='game' and r.get('major_class')==major and r.get('subrange')==ident)}
    family_ids={f['family_uid'] for f in s['families'] if (kind=='country' and f.get('country_uid')==ident) or (kind=='major' and f.get('major_class')==ident) or (kind=='middle' and mode=='game' and f.get('major_class')==major and f.get('subrange')==ident) or f.get('route_uid') in route_ids or f.get('reality_role') in role_ids}
    model_ids={m['model_uid'] for m in s['models'] if m['family_uid'] in family_ids or m.get('route_uid') in route_ids or m.get('reality_role') in role_ids}
    # Deleting a family's base must remove its derivatives as well.
    family_ids.update(m['family_uid'] for m in s['models'] if m['model_uid'] in model_ids and m.get('is_base'))
    model_ids.update(m['model_uid'] for m in s['models'] if m['family_uid'] in family_ids)
    s['families']=[f for f in s['families'] if f['family_uid'] not in family_ids]
    s['models']=[m for m in s['models'] if m['model_uid'] not in model_ids]
    for field in ('deployments','attachments','icons'):
        s[field]=[r for r in s[field] if r.get('model_uid') not in model_ids and r.get('family_uid') not in family_ids]
    s['routes']=[r for r in s['routes'] if r['route_uid'] not in route_ids]
    for r in s['routes'] if role_ids else []:
        r['reality_roles']=[x for x in (r.get('reality_roles') or [r.get('reality_role')]) if x and x not in role_ids];r.pop('reality_role',None)
    for f in s['families']:
        if 'route_uids' in f:f['route_uids']=[x for x in f['route_uids'] if x not in route_ids]
    p['deleted_route_ids']=sorted(set(p.get('deleted_route_ids',[]))|route_ids)
    p['deleted_reality_ids']=sorted(set(p.get('deleted_reality_ids',[]))|role_ids)
    p['reality_catalog']=[r for r in p.get('reality_catalog',[]) if r['id'] not in role_ids]
    for key in role_ids:p.get('reality_position_overrides',{}).pop(key,None)
    if kind=='country':s['countries']=[c for c in s['countries'] if c['country_uid']!=ident]
    if kind=='major':
        for field in ('classification_catalog','reality_classification_catalog'):p[field]=[r for r in p.get(field,[]) if r['code']!=ident]
        for field in ('major_branches','major_labels','numbering_plan'):p.get(field,{}).pop(ident,None)
        if 'classification_order' in p:p['classification_order']['majors']=[x for x in p['classification_order'].get('majors',[]) if x!=ident]
    if kind=='middle':
        field='classification_catalog' if mode=='game' else 'reality_classification_catalog'
        for c in p.get(field,[]):
            if c['code']==major:c['children']=[r for r in c.get('children',[]) if r['key']!=ident]
        tombstone=mode+'/'+major+'/'+ident
        p['deleted_middle_keys']=sorted(set(p.get('deleted_middle_keys',[]))|{tombstone})
        if mode=='game':
            from hio4_numbering import ranges
            existing=ranges(state).get(major,{})
            p.setdefault('numbering_plan',{})[major]=[{'key':key,'capacity':(high-low+1)//10} for key,(low,high) in existing.items() if key!=ident]
    return {'state':s,'counts':{'家族':len(family_ids),'型号':len(model_ids),'游戏定位':len(route_ids),'现实定位':len(role_ids)}}
