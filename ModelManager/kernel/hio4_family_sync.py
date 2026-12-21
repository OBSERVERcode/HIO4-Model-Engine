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
