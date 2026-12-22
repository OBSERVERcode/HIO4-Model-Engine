"""Assign unique model/recipient/route requests to actual host technology tiers."""
import json
from collections import defaultdict
from functools import lru_cache
from hio4_host_profiles import SHARED, host, EXTENDED
from hio4_years import tier_floor


@lru_cache(maxsize=6)
def catalog(key):
    vanilla=json.loads((SHARED/'vanilla_positions.json').read_text('utf8'))
    if key in EXTENDED:return {**vanilla,**EXTENDED[key]['positions']}
    if key in ('utt','kr'):
        return {**vanilla,**json.loads((SHARED/f'{key}_positions.json').read_text('utf8'))}
    return vanilla if key=='vanilla' else {}


def identity(tier):
    return tier['technology']+'/'+tier['equipment']


def assign(requests, host_key, strict=True, locked=(), occupied=()):
    """Requests are keyed by persistent model id, receiving tag and canonical role."""
    result={}
    buckets=defaultdict(lambda:defaultdict(dict))
    for key,(model,year,tiers) in requests.items():
        uid,tag,role=key
        pin=model.get('tech_choices',{}).get(host_key,{}).get(role)
        options={identity(t):t for t in tiers}
        years=tuple(sorted({t['year'] for t in tiers}))
        chosen=options.get(pin)
        if pin and not chosen:
            if strict:raise ValueError(f"{model.get('name_zh',uid)} · {role} 指定的科技档位已失效，请重新选择")
            result[key]={'mode':'invalid'}
            continue
        if not years:continue
        floor=tier_floor(year,years) if isinstance(year,int) else None
        target=chosen['year'] if chosen else floor
        if target is None:
            result[key]={'mode':'early'}
            continue
        buckets[tag,role,years][target][uid]=(key,year,bool(pin))
        result[key]=dict(mode='manual' if pin else 'floor',year=target)
    # Use original occupancy only. No cascades, no future borrowing, no cross-country moves.
    for (tag,role,years),group in buckets.items():
        if (tag,role) in locked or ('*',role) in locked:continue
        for lower,upper in zip(years,years[1:]):
            rows=group.get(lower,{})
            if len(rows)<2 or group.get(upper) or (tag,role,upper) in occupied:continue
            movable=[(y,k) for k,y,pinned in rows.values() if not pinned and lower<y<upper]
            if movable:
                _,key=min(movable,key=lambda item:(-item[0],item[1]))
                result[key]=dict(mode='fill',year=upper)
    for key,entry in result.items():
        if 'year' not in entry:continue
        model,_,tiers=requests[key]
        pin=model.get('tech_choices',{}).get(host_key,{}).get(key[2])
        matches=[t for t in tiers if t['year']==entry['year'] and (not pin or identity(t)==pin)]
        old=model.get('registration_record',{}).get('具体装备')
        pick=next((t for t in matches if t['equipment']==old),None)
        if not pick and len(matches)==1:pick=matches[0]
        if pick:entry.update(technology=pick['technology'],equipment=pick['equipment'])
        else:entry['mode']='ambiguous'
    return result


def project_plan(state, draft=None, live=None, strict=False):
    key=host(state['project'])
    table=catalog(key) if live is None else live
    roles={r['route_uid']:r.get('archetype') for r in state['routes']}
    families={f['family_uid']:f for f in state['families']}
    models={m['model_uid']:m for m in state['models'] if (m.get('enabled') or (live is None and key=='utt' and m.get('registration_record',{}).get('类别')=='海军通用池')) and not m.get('deleted')}
    bindings={(d['model_uid'],d['game_tag']):d for d in state['deployments'] if d.get('enabled',True) and not d.get('deleted')}
    pairs=list(bindings)
    if draft:
        uid=draft['model_uid']
        models[uid]=draft
        pairs=[(i,t) for i,t in pairs if i!=uid]+[(uid,draft.get('recipient_tag') or 'GEN')]
    requests={}
    registered={}
    for uid,tag in pairs:
        m=models.get(uid)
        if not m or (live is not None and tag=='GEN' and m.get('registration_record',{}).get('类别')=='海军通用池'):continue
        # Per-country pins override only this deployment, never the source model.
        binding={} if draft and uid==draft['model_uid'] else bindings.get((uid,tag),{})
        pins=binding.get('tech_choices',{}).get(key,{})
        if pins:
            m={**m,'tech_choices':{key:{**m.get('tech_choices',{}).get(key,{}),**pins}}}
        year=m.get('first_service_year') or families.get(m.get('family_uid'),{}).get('first_service_year')
        link=m.get('registration_links',{}).get(key,{})
        targets=link.get('targets',{}).get(tag,{}) if link.get('role')==m.get('reality_role') else {}
        scoped=link.get('scoped',{}).get(tag,()) if link.get('role')==m.get('reality_role') else ()
        for rid in dict.fromkeys([m.get('route_uid'),*m.get('route_uids',[])]):
            role=roles.get(rid)
            if role:
                tiers=table.get(role,{}).get('tiers',[])
                manual=m.get('tech_choices',{}).get(key,{}).get(role)
                if role in link.get('extra',()) and role not in targets and role not in scoped and role not in binding.get('tech_choices',{}).get(key,{}):
                    continue
                if (targets or scoped) and not manual and role not in targets and role not in scoped:
                    continue
                if role in targets and not manual:
                    options={identity(t):t for t in tiers}
                    pins=targets[role]
                    if not pins or any(pin not in options for pin in pins):
                        if strict:raise ValueError(f'{tag} · {role} 的原登记档位已失效，请核对宿主')
                        registered[uid,tag,role]=dict(mode='invalid')
                        continue
                    ordered=sorted((options[pin] for pin in pins),key=lambda t:(t['year'],identity(t)))
                    slots=[dict(mode='host',year=t['year'],technology=t['technology'],equipment=t['equipment'])
                           for t in ordered]
                    registered[uid,tag,role]=dict(slots[0],registrations=slots)
                    continue
                # A secondary sprite cannot open a future chassis alongside a
                # proven tier. Keep its scope so a later date or pin can use it.
                if (not manual and targets and role in scoped and role in link.get('extra',())
                        and isinstance(year,int) and tiers and year<min(t['year'] for t in tiers)):
                    continue
                requests[uid,tag,role]=(m,year,tiers)
    # IV is an actual host technology/equipment pair. Do not shift dated
    # family members into an empty future tier. Explicit choices stay local.
    # A disabled base can still provide the family's preferred technology.
    bases={m['family_uid']:m for m in state['models'] if m.get('is_base') and m.get('family_uid') and not m.get('deleted')}
    if draft and draft.get('is_base'):bases[draft['family_uid']]=draft
    reasons={}
    for target,(m,year,tiers) in list(requests.items()):
        role=target[2]
        if m.get('tech_choices',{}).get(key,{}).get(role):continue
        base=bases.get(m.get('family_uid'),m)
        rec=base.get('registration_record',{})
        recorded=rec.get('UTT原装备') if key=='utt' and rec.get('定位')==role else None
        inherited=base is not m and any(roles.get(i)==role for i in [base.get('route_uid'),*base.get('route_uids',[])])
        if key!='utt' and not inherited:continue
        if key=='utt' and base.get('original_registrations'):
            source=next((x['record'] for x in base['original_registrations'] if x['record'].get('定位')==role),None)
            if source:
                recorded=source.get('具体装备')
                rec={'UTT原科技':source.get('科技')}

        year=base.get('first_service_year') if inherited else year
        pin=base.get('tech_choices',{}).get(key,{}).get(role)
        supported=[t['year'] for t in tiers]
        floor=tier_floor(year,supported) if isinstance(year,int) and supported else None
        choices=[t for t in tiers if t['year']==floor]
        match=next((t for t in tiers if t['equipment']==recorded and t['technology']==rec.get('UTT原科技')),None)
        chosen=match or (choices[0] if len(choices)==1 else None)
        if recorded and not match and rec.get('UTT原科技') and not pin:
            pin=rec['UTT原科技']+'/'+recorded
        if not pin and chosen and (match or inherited or m.get("preferred_default")):pin=identity(chosen)
        if pin:
            m={**m,'tech_choices':{key:{role:pin}}}
            reasons[target]='family' if inherited else ('host' if match else 'service')
        requests[target]=(m,year,tiers)
    if key=='utt' and live is None:
        from registration_match import grouped_fallback
        # Disambiguate the two 1936 trucks before gap filling. Otherwise
        # the random model UID decides which 1939 vehicle jumps to 1950.
        for target,(m,year,tiers) in requests.items():
            uid,tag,role=target
            if (role!='motorized_equipment' or not m.get('registration_links',{}).get(key)
                    or m.get('tech_choices',{}).get(key,{}).get(role)):continue
            t=grouped_fallback(m,tag,role,tiers,year,'ambiguous')
            if t:
                requests[target]=({**m,'tech_choices':{key:{role:identity(t)}}},year,tiers)
                reasons[target]='host'
    from tier_inheritance import effective_rules
    locked={(r.get('tag'),r.get('role')) for r in effective_rules(state['project'])}
    occupied={(tag,role,s['year']) for (_,tag,role),v in registered.items() for s in v.get('registrations',())}
    result=assign(requests,key,strict=strict,locked=locked,occupied=occupied)
    if key=='utt' and live is None:
        from registration_match import grouped_fallback
        from special_export import registered_grants
        for target,(m,year,tiers) in requests.items():
            uid,tag,role=target
            if not m.get('registration_links',{}).get(key) or m.get('tech_choices',{}).get(key,{}).get(role):
                continue
            if not tiers and role=='ballistic_missile_equipment':
                slots=registered_grants(state['project'],m,tag,role)
                if slots:result[target]=dict(slots[0],registrations=slots)
            elif target in result:
                t=grouped_fallback(m,tag,role,tiers,year,result[target]['mode'])
                if t:result[target]=dict(mode='host',year=t['year'],equipment=t['equipment'],technology=t['technology'])
    for target,mode in reasons.items():
        if result[target].get('mode')=='manual':result[target]['mode']=mode
    # Keep unpinned members on the final tier, including a base moved to fill a gap.
    for target,(model,_,_) in requests.items():
        uid,tag,role=target
        if model.get('tech_choices',{}).get(key,{}).get(role):continue
        parent=bases.get(model.get('family_uid'),{}).get('model_uid')
        slot=result.get((parent,tag,role))
        if parent and parent!=uid and slot and slot.get('equipment'):
            result[target]=dict(slot,mode='family')
    result.update(registered)
    return result


def entries(plan):
    """All bound tiers, keeping project_plan's single-key editor API compatible."""
    for key,slot in plan.items():
        for item in slot.get('registrations') or (slot,):
            yield key,item


def editor_choices(state,draft):
    key=host(state['project'])
    entries=project_plan(state,draft)
    uid=draft['model_uid']
    return [dict(archetype=role,**entry) for (mid,tag,role),entry in entries.items() if mid==uid]
