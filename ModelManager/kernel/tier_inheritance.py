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


def expand(project,country,models,groups,eligible):
    rules=project.get('tier_inheritance',{}).get(host(project),[])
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
        first=min(original)
        boundary=rule.get('start')
        start=next((i for i,t in enumerate(tiers) if t['id']==boundary),None) if boundary else first
        if start is None:raise ValueError('提前使用的起始科技已失效 '+role)
        limit=rule.get('history',0)
        if type(limit)!=int or not -1<=limit<=200:raise ValueError('历史档数无效')
        for i,t in enumerate(tiers):
            eq=t['equipment']
            if i<first:
                sources=[first] if i>=start and not groups.get(eq) else []
            else:
                lower=sorted((j for j in original if j<i),reverse=True)
                if not groups.get(eq):
                    sources=lower[:1] if rule.get('fill') else []
                    if sources and limit:sources=lower if limit<0 else lower[:limit+1]
                else:sources=lower if limit<0 else lower[:limit]
            def visual(uid):
                m=models[uid]
                return (m.get('source_entity') or uid,m.get('source_mesh_override'),str(m.get('manual_icon') or ''))
            seen={visual(uid) for uid in groups.get(eq,{})}
            for j in sources:
                for uid in original[j]:
                    if uid in groups.get(eq,{}) or visual(uid) in seen:continue
                    groups.setdefault(eq,{})[uid]=(role,dict(t,inherited_from=tiers[j]['equipment'],
                        inherit_kind='early' if j>i else 'history' if i in original else 'gap',
                        source_year=tiers[j]['year']))
                    seen.add(visual(uid))
