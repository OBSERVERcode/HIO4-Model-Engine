import copy

def sync_base_families(state):
    for f in state['families']:
        base=next((m for m in state['models'] if m['family_uid']==f['family_uid'] and m.get('is_base') and not m.get('deleted')),None)
        if not base:continue
        for key in ('manual_series','series_name','series_family_label','name_en','name_zh','reality_role','route_uid','route_uids','first_service_year'):
            if key in base:f[key]=copy.deepcopy(base[key])
        if f.get('awaiting_position') and base.get('reality_role'):
            from hio4_numbering import ranges
            from hio4_host_profiles import roles_by_id
            role=roles_by_id(state['project']).get(base['reality_role'],{})
            major,sub=role.get('major'),role.get('subrange')
            if major and sub and major!='X':
                lo,hi=ranges(state).get(major,{}).get(sub,(0,-1))
                member=hi-lo+1>=10
                mode=next((g.get('sort_mode','auto') for g in state['families'] if g is not f
                           and g['country_uid']==f['country_uid'] and g['major_class']==major
                           and g['subrange']==sub and not g.get('deleted')),'auto')
                f.update(major_class=major,subrange=sub,numbering_member=member,sort_mode=mode)
                f.pop('awaiting_position')
                base['numbering_member']=member
        # Numbering is a stable property of the family, never a host projection.
    return state


def normalize_family_bases(state,before=None):
    """A deleted record cannot reserve a base slot. A newly selected base wins."""
    old={m['model_uid']:m for m in (before or {}).get('models',[])}
    groups={}
    for model in state['models']:
        if model.get('deleted'):
            model['is_base']=False;model['numbering_member']=False;model['enabled']=False
            continue
        groups.setdefault(model['family_uid'],[]).append(model)
    for family_uid,models in groups.items():
        bases=[m for m in models if m.get('is_base')]
        selected=[m for m in bases if m['model_uid'] not in old or not old[m['model_uid']].get('is_base') or old[m['model_uid']].get('deleted') or old[m['model_uid']].get('family_uid')!=family_uid]
        if len(bases)>1:
            if len(selected)!=1:raise ValueError('一个家族只能选择一个基础型号，请明确选择新的基础型号')
            winner=selected[0]
            for model in bases:
                if model is winner:continue
                model['is_base']=False
                if not model.get('variant_suffix'):model['variant_suffix']=model.get('name_en','')
                if not model.get('variant_suffix_zh'):model['variant_suffix_zh']=model.get('name_zh','')
        if len(selected)==1:
            winner=selected[0]
            family=next((f for f in state['families'] if f['family_uid']==family_uid),{})
            if winner.get('first_service_year') is None and family.get('first_service_year') is not None:
                winner['first_service_year']=family['first_service_year']
    return state


def family_scope(family, model):
    """Use the stable reality position, falling back to a game-only route."""
    role = model.get('reality_role') or family.get('reality_role')
    route = model.get('route_uid') or family.get('route_uid')
    return (family['country_uid'], ('role', role) if role else ('route', route or ''))


def select_base(family, members, winner):
    """Keep the group labels and the complete names when their naming parent changes."""
    title = family.get('series_name') or family.get('name_en') or family.get('name_zh')
    label = family.get('series_family_label') or family.get('name_en') or family.get('name_zh')
    for model in members:
        model['is_base'] = model is winner
        if model is not winner:
            model['independent_variant_name'] = True
    winner.update(series_name=title or '', manual_series=bool(title), series_family_label=label or '')
    if winner.get('first_service_year') is None:
        winner['first_service_year'] = family.get('first_service_year')


def split_family(state, families, model, new_id, requested=None):
    """Keep the IV path and give every detached model a distinct V label."""
    from hio4_catalog_rules import family_names
    old = families[model['family_uid']]
    if not isinstance(new_id, str) or not new_id.strip() or any(f['family_uid']==new_id for f in state['families']):
        raise ValueError('新家族标识无效或重复')
    if not any(m is not model and not m.get('deleted') and m['family_uid']==old['family_uid'] for m in state['models']):
        raise ValueError('原家族至少保留一个型号')
    family = copy.deepcopy(old)
    family.update(family_uid=new_id, origin_family_uid=new_id, manual_series=True,
                  series_name=old.get('series_name') or old.get('name_en') or old.get('name_zh'),
                  name_en=model.get('name_en'), name_zh=model.get('name_zh'))
    scope = family_scope(old, model)
    family.update(reality_role=model.get('reality_role') or old.get('reality_role'),
                  route_uid=model.get('route_uid') or old.get('route_uid'))
    taken = {family_names(f) for f in families.values() if family_scope(f,{})==scope}
    label = model.get('name_en') or model.get('name_zh') or 'Family'
    if requested:
        title = str(requested.get('series') or '').strip()
        label = str(requested.get('label') or '').strip()
        if not title or not label:
            raise ValueError('请填写系列和家族名称')
        family['series_name'] = title
    family['series_family_label'] = label
    if requested and family_names(family) in taken:
        raise ValueError('同名家族已存在，请从下拉列表选择')
    index = 1
    while family_names(family) in taken:
        index += 1
        family['series_family_label'] = f'{label} ({index})'
    family.pop('manual_order',None)
    family.pop('same_year_order',None)
    family.pop('sort_year_override',None)
    if state['project'].get('export_mode')=='plugin' and family.get('numbering_member',True):
        from hio4_numbering import ranges
        low,high = ranges(state).get(old['major_class'],{}).get(old['subrange'],(0,-1))
        used = sum(f.get('numbering_member',True) for f in families.values()
                   if all(f.get(k)==old.get(k) for k in ('country_uid','major_class','subrange')))
        if used >= (high-low+1)//10:
            family.update(numbering_member=False,origin_overflow=True)
    if family.get('sort_mode')=='manual':
        peers = [f for f in families.values() if all(f.get(k)==old.get(k) for k in ('country_uid','major_class','subrange'))]
        family['manual_order'] = max(f.get('manual_order') or 0 for f in peers)+1
    state['families'].append(family)
    families[new_id] = family


def apply_family_edits(state, before=None):
    """Consume model-editor requests in both preview and the save transaction."""
    families = {f['family_uid']:f for f in state['families'] if not f.get('deleted')}
    # Match the source list before any member moves, including manual numbering.
    numbers = {}
    if before and any(m.get('is_base') and (m.get('_familyTarget') or m.get('_splitFamily')) for m in state['models']):
        from hio4_core import calculate_numbers
        numbers = calculate_numbers(before)
    touched = set()
    for model in state['models']:
        target = model.pop('_familyTarget', None)
        promote = model.pop('_makeBase', False)
        check = model.pop('_familyEdit', False)
        old = model['family_uid']
        if check:
            touched.add(old)
        split = model.pop('_splitFamily', None)
        if not (target or promote or split):
            continue
        if model.get('deleted') or old not in families or (target and target not in families):
            raise ValueError('型号或目标家族不存在，请刷新后重试')
        if model.get('_sourceChange'):
            raise ValueError('请先单独保存来源国家修改，再调整家族')
        if split:
            requested = split if isinstance(split,dict) else None
            if requested:
                split = requested.get('uid')
            split_family(state, families, model, split, requested)
        dest = split or target or old
        group = [m for m in state['models'] if not m.get('deleted') and m['family_uid']==dest]
        base = next((m for m in group if m.get('is_base')), None)
        if dest != old:
            if family_scope(families[old],model) != family_scope(families[dest],base or {}):
                raise ValueError('请选择同一来源国家和同一定位下的家族')
            model.update(family_uid=dest,is_base=False,independent_variant_name=True)
            group.append(model)
            remaining = [m for m in state['models'] if m['family_uid']==old and not m.get('deleted')]
            if remaining and not any(m.get('is_base') for m in remaining):
                winner = min(remaining, key=lambda m:numbers.get(m['model_uid'],''))
                select_base(families[old],remaining,winner)
            if not remaining:
                retired = families.pop(old)
                if any(m['family_uid']==old for m in state['models']):
                    retired['deleted'] = True
                else:
                    state['families'].remove(retired)
            for icon in state.get('icons',[]):
                if icon.get('model_uid')==model['model_uid'] or (not remaining and icon.get('family_uid')==old):
                    icon['family_uid']=dest
        if promote or not base:
            select_base(families[dest],group,model)
        touched.add(dest)
    return touched
