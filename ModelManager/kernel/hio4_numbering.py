"""Versioned, project-owned display ranges; ten slots per family."""
import copy
import re
import uuid


def _stem_parts(state, model):
    families={f['family_uid']:f for f in state['families']}
    countries={c['country_uid']:c for c in state['countries']}
    routes={r['route_uid']:r for r in state['routes']}
    family=families.get(model['family_uid'],{})
    route=routes.get(model.get('route_uid'),{})
    country=countries.get(family.get('country_uid'),{}).get('source_tag','UNKNOWN')
    role=(model.get('source_route_role','MBT') if route.get('adapter')=='land_air_72'
          else route.get('role') or route.get('code') or route.get('archetype') or family.get('subrange','UNKNOWN'))
    return country,role


def _migrate_legacy_stems(state,registry,numbers):
    from hio4_symbols import author_namespace,technical_stem
    for model in state['models']:
        uid=model['model_uid'];entry=registry.get(uid)
        if not entry or not isinstance(entry.get('stem'),str):continue
        country,role=_stem_parts(state,model)
        if entry['stem'].endswith('_'+uuid.UUID(uid).hex):
            entry['stem']=technical_stem(model,numbers.get(uid) or 'T'+str(entry['visual']),country,role)
        else:
            old=re.fullmatch(re.escape(author_namespace(model.get('author')))+r'_([TASVIH]\d+)_'+
                             re.escape(country)+'_'+re.escape(str(role))+'_'+
                             re.escape(model.get('symbol_slug') or 'Model'),entry['stem'])
            if old:entry['stem']=technical_stem(model,old.group(1),country,role)

def ranges(state):
    from hio4_core import SUBRANGES
    result=copy.deepcopy(SUBRANGES)
    plan=state['project'].get('numbering_plan',{})
    if not isinstance(plan,dict):raise ValueError('编号方案必须是对象')
    for major,entries in plan.items():
        if not isinstance(entries,list):raise ValueError('编号区间必须是列表')
        seen=set();offset=0;result[major]={}
        for entry in entries:
            key=entry.get('key');capacity=entry.get('capacity')
            if not key or key in seen or type(capacity) is not int or not 0<=capacity<=100:
                raise ValueError(f'{major}: 区间键重复或家族上限无效')
            seen.add(key)
            if offset+capacity*10>1000:raise ValueError(f'{major}: 家族上限总和不能超过100')
            result[major][key]=(offset,offset+capacity*10-1);offset+=capacity*10
    return result

def freeze_symbols(state,before=None):
    from hio4_variant_names import sync_variant_names
    sync_variant_names(state)
    from hio4_symbols import author_namespace,technical_stem
    project=state['project'];registry=project.setdefault('technical_registry',{})
    previous=copy.deepcopy((before or {}).get('project',{}).get('technical_registry',{}))
    from hio4_core import calculate_numbers
    numbers=calculate_numbers(state)
    if before:
        _migrate_legacy_stems(before,previous,calculate_numbers(before))
        for uid,entry in registry.items():
            if uid in previous and str(entry.get('stem','')).endswith('_'+uuid.UUID(uid).hex):
                entry['stem']=previous[uid]['stem']
    _migrate_legacy_stems(state,registry,numbers)
    if before:
        old_models={m['model_uid']:m for m in before['models']}
        for model in state['models']:
            uid=model['model_uid'];old=old_models.get(uid)
            if not old or uid not in previous or uid not in registry or old.get('author')==model.get('author'):
                continue
            if registry[uid]!=previous[uid]:
                continue
            stem=previous[uid]['stem'];match=re.match(r'^([TASVIH]\d+)_',stem)
            if not match:
                continue
            old_prefix=match.group(0)+author_namespace(old.get('author'))+'_'
            if stem.startswith(old_prefix):
                renamed=match.group(0)+author_namespace(model.get('author'))+'_'+stem[len(old_prefix):]
                previous[uid]['stem']=renamed
                registry[uid]['stem']=renamed
    for uid,value in previous.items():
        if uid in registry and registry[uid]!=value:raise ValueError('永久游戏技术标识不可修改')
        registry[uid]=copy.deepcopy(value)
    # User-visible semantic numbers follow base selection and family ordering.
    # UUID and internal visual identity remain stable; exporters regenerate references together.
    for uid,number in numbers.items():
        if uid in registry and registry[uid].get('stem'):
            registry[uid]['stem']=re.sub(r'^[A-Z]+\d+_',number+'_',registry[uid]['stem'],count=1)
    used=set()
    for uid,entry in registry.items():
        n=entry.get('visual')
        if type(n) is not int or not 1000000<=n<2147483647 or n in used:raise ValueError('技术视觉标识无效或重复')
        used.add(n)
    cursor=max(used,default=999999)+1
    families={f['family_uid']:f for f in state['families']}
    bases={m['family_uid']:m for m in state['models'] if m.get('is_base')}
    for model in sorted(state['models'],key=lambda m:m['model_uid']):
        uid=model['model_uid']
        if uid not in registry:
            country,role=_stem_parts(state,model)
            registry[uid]={'visual':cursor,'stem':technical_stem(model,numbers.get(uid) or 'T'+str(cursor),country,role)};cursor+=1
        model['technical_ident']='T'+str(registry[uid]['visual'])
        model['technical_stem']=registry[uid]['stem']
    if before is not None:
        from semantic_assets import allocate
        allocate(state,before)
    return state


def extend_new_project_ranges(state):
    # Append host-specific categories in unused slots before assigning any model IDs.
    # Leave all pre-existing ranges intact, including custom plans.
    from hio4_core import known_subranges
    current = ranges(state)
    for major, keys in known_subranges(state).items():
        entries = current.get(major,{})
        missing = sorted(keys - entries.keys())
        if not missing:continue
        free = 100 - sum((hi-lo+1)//10 for lo,hi in entries.values())
        if free < len(missing):continue
        plan = [dict(key=k,capacity=(hi-lo+1)//10) for k,(lo,hi) in entries.items()]
        size,remainder = divmod(free,len(missing))
        plan.extend(dict(key=k,capacity=size+int(i<remainder)) for i,k in enumerate(missing))
        state['project'].setdefault('numbering_plan',{})[major]=plan
