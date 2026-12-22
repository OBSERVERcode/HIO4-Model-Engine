"""Derive per-recipient candidate cards. Never move a source model or change its tech."""
from collections import defaultdict
from hio4_tier_plan import catalog,identity
from hio4_host_profiles import host


def tree(project):
    routes={role:[dict(year=t['year'],equipment=t['equipment'],technology=t['technology'],
                        id=identity(t),parent=t.get('parent','')) for t in row.get('tiers',[])]
            for role,row in catalog(host(project)).items() if row.get('tiers')}
    # Role variants may refer to the *base* chassis of the previous technology.
    # Accept that edge only when the two base unlocks also form a direct chain.
    edges={(a['technology'],b['technology'],a['equipment']) for tiers in routes.values()
           for a,b in zip(tiers,tiers[1:]) if b['parent']==a['equipment']}
    for tiers in routes.values():
        for a,b in zip(tiers,tiers[1:]):
            if (a['technology'],b['technology'],b['parent']) in edges:
                b['parent']=a['equipment']
    return routes


def route_issue(tiers):
    if len({t['year'] for t in tiers})!=len(tiers) or len({t['equipment'] for t in tiers})!=len(tiers):
        return '同年多档或重复装备，请先移除该自动继承规则并逐档指定'
    if any(t['parent'] and t['parent']!=tiers[i-1]['equipment'] for i,t in enumerate(tiers) if i):
        return '检测到平行装备分支，请按装备单独指定'
    return ''


def route_choices(project):
    choices=tree(project)
    for tiers in choices.values():
        tiers.sort(key=lambda t:t['year'])
        if tiers:tiers[0]['blocked']=route_issue(tiers)
    return choices


def validate_preferences(project):
    profiles=project.get('tier_preferences',{})
    if not isinstance(profiles,dict):
        raise ValueError('科技继承设置无效')
    for cfg in profiles.values():
        if (not isinstance(cfg,dict) or cfg.keys()-{'history','history_enabled','fill_enabled'}
                or any(type(cfg.get(k,True))!=bool for k in ('history_enabled','fill_enabled'))
                or type(cfg.get('history',1))!=int or cfg.get('history',1) not in (1,2,3,-1)):
            raise ValueError('科技继承开关或范围无效')


def effective_rules(project):
    """Overlay the host-wide history depth without rewriting existing exceptions."""
    key=host(project)
    saved=project.get('tier_inheritance',{}).get(key,[])
    cfg=project.get('tier_preferences',{}).get(key,{})
    validate_preferences(project)
    depth=cfg.get('history') if cfg.get('history_enabled',True) else 0
    allowed={role for role,tiers in route_choices(project).items()
             if len(tiers)>1 and not tiers[0]['blocked']} if depth else set()
    # Only host-wide rules own gap filling. Legacy country rows may still set
    # history depth, but cannot enable, suppress or move the shared boundary.
    shared={r['role']:r for r in saved if r['tag']=='*'}
    rules=[]
    wildcard=set()
    for item in saved:
        rule=dict(item)
        role=rule['role']
        if rule['tag']!='*':
            if depth is not None or (not rule.get('history') and (rule.get('fill') or rule.get('start'))):
                continue
            common=shared.get(role,{})
            rule.update(fill=common.get('fill',False),start=common.get('start',''))
        if not cfg.get('fill_enabled',True):rule.update(fill=False,start='')
        if depth is not None:rule['history']=depth if role in allowed else 0
        if rule['tag']=='*':wildcard.add(role)
        rules.append(rule)
    rules.extend(dict(tag='*',role=role,fill=False,start='',history=depth)
                 for role in sorted(allowed-wildcard))
    # Keep explicit zero history when the role also has a global history rule.
    active={r['role'] for r in rules if r.get('fill') or r.get('start') or r.get('history')}
    return [r for r in rules if r['role'] in active]


def expand(project,country,models,groups,eligible,*,homes):
    rules=effective_rules(project)
    if not rules:return
    table=tree(project)
    selected={}
    for rule in rules:
        if rule.get('tag') not in ('*',country):continue
        role=rule['role']
        if role not in table:raise ValueError('继承路线已失效，请重新设置 '+role)
        if role not in selected or rule['tag']==country:selected[role]=rule
    for role,rule in selected.items():
        tiers=sorted(table[role],key=lambda t:t['year'])
        issue=route_issue(tiers)
        if issue:raise ValueError(issue+' '+role)
        original=defaultdict(list)
        for i,t in enumerate(tiers):
            for uid,(r,slot) in groups.get(t['equipment'],{}).items():
                model=models[uid]
                if uid not in eligible or r!=role or slot.get('project_unlock') or (model.get('source_inventory') or {}).get('special_projects'):continue
                if slot.get('technology')==t['technology']:original[i].append(uid)
        if not original:continue
        domestic={i:[uid for uid in bucket if homes.get(models[uid].get('family_uid'))==country]
                  for i,bucket in original.items()}
        domestic={i:u for i,u in domestic.items() if u}
        first=min(domestic,default=len(tiers))
        boundary=rule.get('start')
        start=next((i for i,t in enumerate(tiers) if t['id']==boundary),None) if boundary else first
        if start is None:raise ValueError('提前使用的起始科技已失效 '+role)
        limit=rule.get('history',0)
        if type(limit)!=int or not -1<=limit<=200:raise ValueError('历史档数无效')
        for i,t in enumerate(tiers):
            eq=t['equipment']
            if groups.get(eq):
                donors=original
                lower=sorted((j for j in original if j<i),reverse=True)
                sources=lower if limit<0 else lower[:limit]
                kind='history'
            elif i<first:
                donors=domestic
                sources=[first] if domestic and i>=start else []
                kind='early'
            else:
                donors=domestic
                lower=sorted((j for j in domestic if j<i),reverse=True)
                sources=(lower if limit<0 else lower[:limit+1]) if rule.get('fill') else []
                kind='gap'
            def visual(uid):
                m=models[uid]
                return (m.get('source_entity') or uid,m.get('source_mesh_override'),str(m.get('manual_icon') or ''))
            seen={visual(uid) for uid in groups.get(eq,{})}
            for j in sources:
                for uid in donors[j]:
                    if uid in groups.get(eq,{}) or visual(uid) in seen:continue
                    groups.setdefault(eq,{})[uid]=(role,dict(t,inherited_from=tiers[j]['equipment'],
                        inherit_kind=kind,
                        source_year=tiers[j]['year']))
                    seen.add(visual(uid))
