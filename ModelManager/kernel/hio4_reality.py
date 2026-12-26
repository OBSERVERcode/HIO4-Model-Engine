"""Versioned official role defaults; never replaces user-authored mappings."""
import json
import hashlib
import uuid
from pathlib import Path

SHARED=Path(__file__).resolve().parents[1]/'shared'
VERSION=3

# Frozen seed fields reproduce the route IDs of pre-split projects. The current
# real-world tree never determines a route UUID, class or equipment definition.
from hio4_host_profiles import GAME_LINKS
SEEDS=[{**row['legacy'],**row,**row.get('seed',{})} for row in GAME_LINKS.values()
       if 'legacy' in row and not row.get('profile_role')]


def validate_locks(before, after):
    """Reject changes to official identities and established exact role mappings."""
    for profile,links in after['project'].get('role_links',{}).items():
        old=before['project'].get('role_links',{}).get(profile,{})
        for role,ids in links.items():
            if ids!=old.get(role) and (not isinstance(ids,list) or len(ids)>1):
                raise ValueError('每个现实定位只能对应一个游戏定位')
    protected=('official_catalog_key','name','archetype','definition_source','definition_kind')
    current={r['route_uid']:r for r in after['routes']}
    for route in before['routes']:
        if route.get('official_catalog_key') or route.get('definition_verified'):
            updated=current.get(route['route_uid'])
            if updated is None and route['route_uid'] in after['project'].get('deleted_route_ids',[]):continue
            if updated is not None:
                from hio4_routes import validate_template_fields
                validate_template_fields(updated)
            if updated is None or (route.get('definition_verified') and not updated.get('definition_verified')) or any(updated.get(k)!=route.get(k) for k in protected):
                raise ValueError('官方定位已锁定，不能删除或修改其名称及装备定义')
    roles=SEEDS
    for role in roles:
        if role['mapping_status']!='exact':
            continue
        def destinations(state):
            return {r['route_uid'] for r in state['routes'] if role['id'] in (r.get('reality_roles') or [r.get('reality_role')])}
        removed=set(after['project'].get('deleted_route_ids',[]))
        if role['id'] in after['project'].get('deleted_reality_ids',[]):continue
        if destinations(before)-removed!=destinations(after):
            raise ValueError(f"官方现实定位映射已锁定：{role['code']} {role['name']}")

def apply_defaults(state):
    project=state['project']
    if project.get('official_reality_version',0)>=VERSION:
        return state
    roles=SEEDS
    definitions=json.loads((SHARED/'official_equipment.json').read_text('utf-8'))
    definitions.update({r['name']:r for r in json.loads((SHARED/'official_registry.json').read_text('utf-8'))})
    from hio4_core import SUBRANGES
    from hio4_routes import resolve_route
    categories=project.setdefault('classification_catalog',[])
    for role in roles:
        major,sub=role['major'],role['subrange']
        if sub not in SUBRANGES.get(major,{}):
            category=next((c for c in categories if c['code']==major),None)
            if category is None:
                category={'code':major,'children':[]};categories.append(category)
            if not any(c['key']==sub for c in category['children']):
                category['children'].append({'key':sub,'code':sub.upper(),'name':role['group']})
        if any(role['id'] in (r.get('reality_roles') or [r.get('reality_role')]) for r in state['routes']):
            continue
        key=role['official_key']
        identity=f'{major}/{sub}/{key}'
        route=next((r for r in state['routes'] if r.get('official_catalog_key')==identity),None)
        if route is None:
            definition=definitions[key]
            # Stable before the first save: repeated read-only loads must not change references.
            digest=hashlib.sha256(f"{project['project_uid']}:{identity}".encode()).digest()
            route={'route_uid':str(uuid.UUID(bytes=digest[:16],version=4)),'official_catalog_key':identity,
                   'name':role['name'],'code':role['code'],'archetype':key,
                   'major_class':major,'subrange':sub,'branch':role['branch'],
                   'kind':'direct_pool' if role['branch']=='sea' else 'auxiliary',
                   'adapter':'pending_official','configuration_status':'needs_adapter',
                   'configuration_note':'官方定位已核对，生成适配及资源链仍需验证。',
                   'definition_source':definition['source'],
                   'definition_kind':role['definition_kind'],'evidence_scope':'本机官方安装文件，2026-11-26',
                   'runtime_status':'untested','reality_roles':[]}
            if route['kind']=='auxiliary':
                resolved=resolve_route(route)
                if resolved.get('configuration_status')=='template_matched':
                    route.update(resolved)
            state['routes'].append(route)
        route.setdefault('reality_roles',[]).append(role['id'])
    # Include every official equipment key, not only keys referenced by the real-world list.
    registry=json.loads((SHARED/'official_registry.json').read_text('utf-8'))
    present={r.get('archetype') for r in state['routes'] if r.get('official_catalog_key')}
    labels={'auxiliary':'辅助舰艇','artillery':'炮兵装备','rail':'铁路装备','missile':'导弹装备','super_heavy':'超重型坦克','land_cruiser':'陆地巡洋舰'}
    for definition in registry:
        key=definition['name']
        if key in present:continue
        major,sub=definition['major_class'],definition['subrange']
        if sub not in SUBRANGES.get(major,{}):
            category=next((c for c in categories if c['code']==major),None)
            if category is None:category={'code':major,'children':[]};categories.append(category)
            if not any(c['key']==sub for c in category['children']):category['children'].append({'key':sub,'code':sub.upper(),'name':labels.get(sub,sub)})
        identity='registry/'+key
        digest=hashlib.sha256(f"{project['project_uid']}:{identity}".encode()).digest()
        state['routes'].append({'route_uid':str(uuid.UUID(bytes=digest[:16],version=4)),'official_catalog_key':identity,'code':definition['code'],'name':definition['label'],'archetype':key,'major_class':major,'subrange':sub,'branch':definition['branch'],'kind':'direct_pool' if definition['branch']=='sea' else 'auxiliary','adapter':'pending_official','configuration_status':'needs_adapter','configuration_note':'官方定义已登记；链路尚待适配，不代表可以直接生成。','definition_source':definition['source'],'definition_kind':definition['definition_kind'],'runtime_status':'untested','reality_roles':[]})
        present.add(key)
    # Version 3: normalize the equipment hierarchy and rebind catalogue roles.
    index={d['name']:d for d in registry}
    canonical={}
    for route in state['routes']:
        if route.get('official_catalog_key') and route.get('archetype') in index:
            d=index[route['archetype']]
            route.update(name=d['label'],code=d['code'],major_class=d['major_class'],subrange=d['subrange'],branch=d['branch'])
            canonical.setdefault(d['name'],route)
    role_ids={r['id'] for r in roles}
    for route in state['routes']:
        route['reality_roles']=[x for x in (route.get('reality_roles') or [route.get('reality_role')]) if x and x not in role_ids]
        route.pop('reality_role',None)
    for role in roles:
        canonical[role['official_key']]['reality_roles'].append(role['id'])
    project['official_reality_version']=VERSION
    return state
