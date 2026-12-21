"""Project role identities and host-specific mapping overlays."""
import copy,json
from pathlib import Path

SHARED=Path(__file__).resolve().parents[1]/'shared'
PROFILES=json.loads((SHARED/'host_profiles.json').read_text('utf8'))
PROFILES['kr']={**PROFILES['vanilla'],'label':'Kaiserreich (KR)','badge':'KR',
                'changed_positions':list(json.loads((SHARED/'kr_positions.json').read_text('utf8')))}
EXTENDED=json.loads((SHARED/'extended_hosts.json').read_text('utf8'))
for key,data in EXTENDED.items():
    PROFILES[key]={**PROFILES['vanilla'],'label':data['badge'],'badge':data['badge'],
                   'routes':data['routes'],'changed_positions':list(data['positions'])}
ROLES={r['id']:r for r in json.loads((SHARED/'reality_catalog.json').read_text('utf8'))}
# Preserve the common pre-split IFV placement; it is a catalog definition,
# not a property of the currently selected game's chassis tree.
ROLES['ifv'].update(group='步兵战车',subrange='ifv')
HOST_FAMILIES={key:{r['archetype'] for r in profile['routes']} for key,profile in PROFILES.items()}
EXCLUSIVE=set().union(*HOST_FAMILIES.values())
TIER_ALIASES={key for profile in PROFILES.values() for key in profile.get('tier_aliases',{})}


def host(project):
    return (project.get('model_import') or {}).get('host_kind','vanilla')


def ensure_profile(state):
    p=state['project']
    # Snapshot display identities once. Host labels and patches belong to game routes.
    if 'reality_snapshot' not in p:
        p['reality_snapshot']=[{k:r[k] for k in ('id','major','subrange','group','branch','code','name','en') if k in r}
                               for r in ROLES.values()]
    profile=PROFILES.get(host(p),{})
    if profile.get('roles'):
        keys={r.get('archetype') for r in state['routes']}
        ids={r['id'] for r in p.get('reality_catalog',[])}
        for route in profile['routes']:
            if route['archetype'] not in keys and route['route_uid'] not in p.get('deleted_route_ids',[]):
                state['routes'].append(copy.deepcopy(route))
        for role in PROFILES['vanilla']['roles']:
            if role['id'] not in ids and role['id'] not in p.get('deleted_reality_ids',[]):
                p.setdefault('reality_catalog',[]).append(copy.deepcopy(role))
    # Migrate only the imported aliases, never an edited role or a source record.
    if p.get('utt_assignment_version')!=2 or p.get('standard_role_version')==1:
        return
    aliases=PROFILES['utt']['aliases']
    old={x['id']:aliases[x['id']] for x in p.get('reality_catalog',[])
         if x['id'] in aliases and x['name']==ROLES[aliases[x['id']]]['name']
         and x['id'] not in p.get('reality_position_overrides',{})}
    for item in state.get('families',[])+state.get('models',[]):
        target=old.get(item.get('reality_role'))
        if not target:continue
        row=ROLES[target]
        item.update(reality_role=target,reality_major=row['major'],reality_group=row['group'])
    for route in state['routes']:
        if route.get('reality_roles'):
            route['reality_roles']=[r for r in route['reality_roles'] if r not in old]
    p['reality_catalog']=[x for x in p.get('reality_catalog',[]) if x['id'] not in old]
    p['standard_role_version']=1


def effective_routes(state):
    p=state['project']
    key=host(p)
    defaults=PROFILES.get(key,{}).get('links',{})
    links=p.get('role_links',{}).get(key,{})
    result=[]
    claimed=set()
    for route in state['routes']:
        family=route.get('archetype')
        if family in EXCLUSIVE and family not in HOST_FAMILIES.get(key,()) and not route.get('definition_verified'):continue
        if family in TIER_ALIASES and not route.get('definition_verified'):continue
        roles=[r for r in route.get('reality_roles') or [route.get('reality_role')] if r and r not in defaults and r not in links]
        if family not in claimed and (route.get('official_catalog_key') or family in EXCLUSIVE or route.get('definition_verified')):
            roles.extend(r for r,targets in defaults.items() if r not in links and family in targets)
            claimed.add(family)
        roles.extend(r for r,targets in links.items() if route['route_uid'] in targets)
        result.append(dict(route,reality_roles=list(dict.fromkeys(roles))))
    return result


def carry_roles(source,target,rows):
    # Preserve project-specific definitions without importing another host's links.
    available=roles_by_id(source)
    existing=roles_by_id(target)
    needed={key for row in rows for key in [row.get('reality_role'),*row.get('additional_roles',[])] if key}
    for key in sorted(needed-existing.keys()):
        if key not in available or key in target.get('deleted_reality_ids',[]):
            raise ValueError('请先恢复缺失的现实定位 '+key)
        target.setdefault('reality_catalog',[]).append(copy.deepcopy(available[key]))


def roles_by_id(project):
    labels={r['id']:r for r in project.get('reality_snapshot',[])}
    overrides=project.get('reality_position_overrides',{})
    base={**ROLES,**{k:{**ROLES.get(k,{}),**v} for k,v in labels.items()}}
    return {r['id']:{**r,**overrides.get(r['id'],{})}
            for r in [*base.values(),*project.get('reality_catalog',[])]
            if r['id'] not in project.get('deleted_reality_ids',[])}
