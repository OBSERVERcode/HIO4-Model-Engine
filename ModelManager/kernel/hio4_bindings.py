"""Equipment bindings are derived data, owned by the position mapping."""
def sync_bindings(state):
    from hio4_source_build import binding_spec, project_binding
    families={f['family_uid']:f for f in state['families']}
    from hio4_host_profiles import ensure_profile,effective_routes,roles_by_id,host
    ensure_profile(state)
    routes=effective_routes(state)
    roles=roles_by_id(state['project'])
    by_id={r['route_uid']:r for r in routes}
    by_role={}
    by_equipment={}
    host_key=host(state['project'])
    tier_lookup=None
    for route in routes:
        if route.get('archetype'):
            by_equipment.setdefault(route['archetype'],[]).append(route)
        for role in route['reality_roles']:
            by_role.setdefault(role,[]).append(route)
    for model in state['models']:
        if model.get('deleted'):
            continue
        family=families.get(model.get('family_uid'),{})
        role=model.get('reality_role') or family.get('reality_role')
        if role in roles:
            placement=dict(reality_major=roles[role]['major'],reality_group=roles[role].get('group',''))
            model.update(placement)
            if model.get('is_base'):family.update(placement)
        link=(model.get('model_route_links') or {}).get(host_key) or {}
        if model.get('mapping_disabled'):
            selected=[]
        elif 'route_uid' in link:
            selected=[by_id[link['route_uid']]] if link['route_uid'] in by_id else []
        elif role:
            # A single appearance may have several confirmed catalog roles.
            # Coalescing by route keeps vanilla's shared target unique.
            roles_for_model=[role,*model.get('additional_roles',[])]
            selected=list({r['route_uid']:r for item in roles_for_model for r in by_role.get(item,[])}.values())
            # A reviewed model can keep its original host equipment after
            # correcting its real role. Never guess between duplicate definitions.
            if link and link.get('role')==role and len(roles_for_model)==1:
                matches=by_equipment.get(link.get('archetype'),[])
                selected=matches if len(matches)==1 else []
        elif not model.get('source_recipe'):
            continue
        else:
            ids=model.get('route_uids') or ([model['route_uid']] if model.get('route_uid') else []) or family.get('route_uids') or ([family['route_uid']] if family.get('route_uid') else [])
            if model.get('host_routes') is not None:ids=model.get('route_uids',[])
            selected=[by_id[uid] for uid in dict.fromkeys(ids) if uid in by_id]
        primary=model.get('route_uid')
        if role and selected:
            manual=state['project'].get('role_links',{}).get(host_key,{}).get(role,[])
            if manual:
                primary=manual[0]
        selected.sort(key=lambda r:r['route_uid']!=primary)
        if role and not selected:
            model['host_unmapped']=True
        else:model.pop('host_unmapped',None)
        if model.get('source_recipe') and (model.get('source_inventory') or {}).get('registration_group'):
            from registration_groups import projection, tier_index
            if tier_lookup is None:
                tier_lookup=tier_index(host_key)
                unique={k:v[0] for k,v in by_equipment.items() if len(v)==1 and
                        not project_binding(v[0])['route'].startswith('unsupported:')}
            links=model.setdefault('registration_links',{})
            manual=(model.get('model_route_links') or {}).get(host_key) or role in state['project'].get('role_links',{}).get(host_key,{})
            extra={} if manual or not selected else unique
            if group:=projection(model,selected,tier_lookup,extra,by_role):
                links[host_key]=group
                selected.extend(extra[k] for k in group['extra'])
            else:
                links.pop(host_key,None)
        model['route_uids']=[r['route_uid'] for r in selected]
        model['route_uid']=selected[0]['route_uid'] if selected else ''
        if model.get('is_base') and role:
            family.update(route_uids=list(model['route_uids']),route_uid=model['route_uid'],reality_role=role)
        if not model.get('source_recipe'):continue
        bindings=[]
        for route in selected:
            binding=project_binding(route)
            if not any(b['route']==binding['route'] for b in bindings):
                bindings.append(binding)
        model['equipment_bindings']=bindings
        if bindings and not bindings[0]['route'].startswith('unsupported:'):
            model['source_route_role']=selected[0].get('code') or binding_spec(bindings[0])[3]
        else:model.pop('source_route_role',None)
    return state


def transition(before,draft):
    """Keep the primary route and fallback routes scoped to the host they came from."""
    from hio4_host_profiles import host
    from hio4_model_import import import_settings,DEFAULTS
    old,new=host(before['project']),host(draft['project'])
    from host_links_027f import switch
    switch(draft,old,new)
    previous=import_settings(before['project'].get('model_import'))
    settings=import_settings(draft['project']['model_import'])
    profiles={**previous.get('host_profiles',{}),**settings.get('host_profiles',{})}
    profiles[old]={k:previous[k] for k in DEFAULTS if k not in ('name_format','name_language','debug_names')}
    settings['host_profiles']=profiles
    draft['project']['model_import']=settings
    for model in draft['models']:
        if model.get('deleted') or not model.get('source_recipe'):continue
        ids=model.get('route_uids') or []
        primary=model.get('route_uid')
        original=list(dict.fromkeys(([primary] if primary else [])+ids))
        if not original and not model.get('host_routes') and not model.get('reality_role'):continue
        routes=model.setdefault('host_routes',{})
        routes[old]=original
        selected=routes.get(new,[])
        model.update(route_uid=selected[0] if selected else '',route_uids=list(selected))


def switch_preview(db,state,options):
    from hio4_core import save
    from hio4_tier_plan import project_plan
    proposed={**state,'project':{**state['project'],'model_import':options}}
    draft=save(db,proposed,'保存宿主装备适配',state['project']['revision'],preview=True)
    previous={m['model_uid']:m for m in state['models']}
    def targets(data):
        routes={r['route_uid']:r.get('archetype') or r['route_uid'] for r in data['routes']}
        return {m['model_uid']:[routes.get(i,i) for i in m.get('route_uids',[])] for m in data['models']}
    old,new=targets(state),targets(draft)
    rows=[]
    for m in draft['models']:
        if m.get('deleted') or not m.get('enabled'):continue
        uid=m['model_uid']
        if old.get(uid)!=new[uid] or m.get('host_unmapped') or previous[uid].get('host_unmapped'):
            rows.append(dict(uid=uid,name=m.get('name_zh') or m.get('name_en') or uid,
                        before=old.get(uid,[]),after=new[uid],missing=bool(m.get('host_unmapped'))))
    initial,final=project_plan(state),project_plan(draft)
    tiers=[]
    def describe(value):
        if value.get('registrations'):
            return ' / '.join(t['technology']+'/'+t['equipment'] for t in value['registrations'])
        return '/'.join((value['technology'],value['equipment'])) if value.get('technology') and value.get('equipment') else value.get('mode','—')
    for key in sorted(initial.keys()|final.keys()):
        uid,tag,role=key
        a,b=describe(initial.get(key,{})),describe(final.get(key,{}))
        if a!=b:tiers.append(dict(uid=uid,name=previous[uid].get('name_zh') or uid,tag=tag,role=role,before=a,after=b))
    invalid=[dict(uid=uid,tag=tag,role=role) for (uid,tag,role),value in final.items()
             if value.get('mode')=='invalid']
    links=draft['project'].get('host_links_027f',{})
    old=(state['project'].get('model_import') or {}).get('host_kind','vanilla')
    active=links.get(old,{})
    scoped=dict(saved=len(active.get('bindings',{})),groups=len(active.get('rules',{})),
                restored=options.get('host_kind','vanilla') in links) if links else None
    return dict(hostLinks=scoped,tiers=tiers,rows=sorted(rows,key=lambda r:not r['missing']),unmapped=sum(r['missing'] for r in rows),invalid=invalid)
