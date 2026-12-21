"""Static country evidence for special projects, independent of country selection in the UI."""
from collections import defaultdict
import re
from hio4_source_scan import parse

TAG=re.compile(r'[A-Z][A-Z0-9]{2}')


def country_filter(nodes,any_of=False):
    """None means no provable positive bound. Never turn a negation into a recipient."""
    bounds=[]
    for n in nodes:
        key=(n['key'] or '').lower()
        v=n['value']
        allowed=None
        if n['op']=='=':
            if key in ('original_tag','tag') and isinstance(v,str) and TAG.fullmatch(v):
                allowed={v}
            elif key=='always' and v=='no':
                allowed=set()
            elif key in ('or','and') and isinstance(v,list):
                allowed=country_filter(v,key=='or')
        if allowed is not None:bounds.append(allowed)
        elif any_of:return None
    if not bounds:return None
    return (set.union if any_of else set.intersection)(*bounds)


def project_tags(record):
    """Only literal eligibility and guarded outputs. A UI visibility rule isn't a grant."""
    codes=[*record.get('conditions',[]),*record.get('allow',[])]
    bounds=[]
    for key in ('output','grant','call','context'):
        part=record.get(key,{})
        codes.extend(part.get('limits',[]))
        for frame in part.get('path',[]):
            if frame['key'].lower() in ('if','else_if'):
                codes.extend(g['code'] for g in frame.get('guards',[]) if g['key']=='limit')
    for code in codes:
        for node in parse(code):
            if node['key'] not in ('allowed','available','allow','limit') or not isinstance(node['value'],list):continue
            value=country_filter(node['value'])
            if value is not None:bounds.append(value)
    return set.intersection(*bounds) if bounds else None


def infer_origin(item,known):
    """Country-specific use alone (e.g. an icon pool) doesn't establish model ownership."""
    records=item.get('special_projects',[])
    if not records or item.get('plugin_card'):return None
    scopes={r['scope'] for r in item.get('original_routes',[]) if r.get('scope')}
    if 'default' in scopes or len(scopes)>1:return 'GEN'
    bound=set()
    for r in records:
        countries=project_tags(r)
        if countries is None:
            # An unguarded need/sprite identifies the role, not a second explicit grant
            # of the model named by a guarded create_equipment_variant.
            if r.get('link') in ('unit.need','unit.sprite','equipment.sprite'):continue
            if r.get('context') or not r.get('scope'):return None
            continue
        if not countries:return 'GEN'
        bound.update(countries)
    if not bound:return None
    if len(bound)!=1 or scopes-bound:return 'GEN'
    tag=next(iter(bound))
    return tag if tag in known else 'GEN'


def model_matrix(project,tiers,tags):
    """Index installed vanilla assets once, then run the same two stage choices as preview.
    A default is a reusable source, even when a national override exists elsewhere.
    """
    from host_art import model_layers,roots,stamp,entity_names,pool_nodes,pick,declared_field,select_model
    from hio4_tier_plan import host
    if host(project)!='vanilla':raise ValueError('原版宿主才可核对原版国家分支')
    sources=tuple(roots(project))
    if not sources:raise ValueError('请先连接游戏目录')
    layers=model_layers(project)
    available=set()
    scopes=defaultdict(set)
    seen=set()
    for _,root in layers:
        for f in (root/'gfx/entities').glob('*.asset'):
            available.update(entity_names(f,tuple(stamp(f) or ())))
        for f in sorted((root/'gfx/interface/equipmentdesigner/graphic_db').glob('*.txt')):
            if f.name.casefold() in seen:continue
            seen.add(f.name.casefold())
            for c in pool_nodes(f,tuple(stamp(f) or ())):
                if not c['key'] or not isinstance(c['value'],list):continue
                for n in c['value']:
                    if n['key'] and isinstance(n['value'],list):scopes[n['key'].lower()].add(c['key'])
    result={}
    for tier in tiers:
        eq=tier['equipment']
        level=declared_field(sources,tier,False,'visual_level')
        if level is None:level=tier.get('level')
        declarations=[declared_field(sources,tier,research,'model') for research in (False,True)]
        pools={}
        result[eq]={}
        for tag in [None,*sorted(set(tags))]:
            scope=tag if tag in scopes[eq.lower()] else None
            if scope not in pools:
                pools[scope]=pick(sources,scope,eq,tier.get('unit'),model_only=layers[len(sources):],vanilla=True)
            stages={}
            for research,stage in enumerate(('production','research')):
                selection=select_model(available,tag,tier,tier,research,declarations[research],level,pools[scope],True)
                stages[stage]=selection
            result[eq][tag or 'default']=stages
    return result


def model_origins(matrix):
    """Index by selected entity, never by model-name prefix or localised display name."""
    users=defaultdict(set)
    for by_country in matrix.values():
        for tag,stages in by_country.items():
            for pick in stages.values():
                if entity:=pick.get('models'):users[entity].add(tag)
    return {entity:next(iter(tags)) if len(tags)==1 and 'default' not in tags else 'GEN'
            for entity,tags in users.items()}


def installed_origins(state):
    from hio4_tier_plan import host
    from interface_config import ui_catalog
    if host(state['project'])!='vanilla':return {}
    data=ui_catalog(state)
    tiers=[t for t in data['tiers'] if t.get('special') and not t['role'].startswith(('railway','train_'))]
    if not tiers or not data['hostTags']:return {}
    return model_origins(model_matrix(state['project'],tiers,data['hostTags']))

