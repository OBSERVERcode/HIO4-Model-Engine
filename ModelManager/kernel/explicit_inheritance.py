"""Resolve explicit deployments against the same recipient and technology route."""
from collections import defaultdict
from decimal import Decimal

from tier_inheritance import effective_rules, route_choices


def signature(card, rule):
    # Preserve conditional alternatives while suppressing the same visual twice.
    return (card['entity'], rule.get('mode','managed'),
            *(rule.get(k,'') for k in ('limit','ideologies','cultures','sub_units',
                                        'native_models','native_icons')))


def weight(card, rule):
    return Decimal(card['weight'])


def fill_equipment(project, pending, library, recipients, public_pools=(), *, homes):
    rules = {(r['tag'],r['role']): r for r in effective_rules(project)}
    if not any(r.get('fill') or r.get('history') or r.get('start') for r in rules.values()):
        return pending
    occupied = defaultdict(list)
    reserved = {pool['equipment'] for pool in public_pools if pool.get('models')}
    for card, rule in pending:
        if card.get('inherited_from') or rule.get('mode')=='icons':
            continue
        tags = recipients(rule)
        if '*' in tags:
            reserved.add(card['equipment'])
            continue
        for tag in sorted(tags):
            occupied[tag,card['equipment']].append((card, rule))

    choices = route_choices(project)
    tags = sorted({tag for tag, _ in occupied})
    result, replaced = [], set()
    for role in sorted({role for _,role in rules}):
        tiers = choices.get(role)
        if not tiers or tiers[0]['blocked']:
            continue
        for tag in tags:
            options = rules.get((tag,role),rules.get(('*',role),{}))
            limit = options.get('history',0)
            if type(limit)!=int or not -1<=limit<=200:
                raise ValueError('历史档数无效')
            if not options.get('fill') and not limit and not options.get('start'):
                continue
            # Each bucket represents an original unlock, never a derived copy.
            lower = []
            domestic = []
            early = []
            boundary = options.get('start')
            collecting = False
            for tier in tiers:
                eq = tier['equipment']
                current = occupied.get((tag,eq),[])
                if eq in reserved and not current:
                    lower.clear()
                    domestic.clear()
                    early.clear()
                    boundary,collecting = None,False
                    continue
                if boundary and tier.get('id')==boundary:
                    collecting = True
                if current:
                    replaced.add((tag,eq))
                    direct = [(card,rule) for card,rule in current
                              if rule.get('equipment') and not card.get('project_unlock')
                              and not (library[card['uid']].get('source_inventory') or {}).get('special_projects')]
                    if not direct:
                        lower.clear()
                        domestic.clear()
                        early.clear()
                        boundary,collecting = None,False
                        continue
                    direct.sort(key=lambda pair: -weight(*pair))
                    local=[(c,r) for c,r in direct if all(
                        homes.get(library[uid].get('family_uid'))==tag
                        for uid in {c['uid'],c.get('model_uid') or c['uid']})]
                    if local:
                        boundary,collecting = None,False
                        for earlier in early:
                            copy_tier(earlier,role,tag,[],[local],'early',result)
                            replaced.add((tag,earlier['equipment']))
                        early.clear()
                        domestic.insert(0,local)
                    if limit and lower:
                        copy_tier(tier,role,tag,current,lower if limit<0 else lower[:limit],'history',result)
                    lower.insert(0,direct)
                elif domestic and options.get('fill'):
                    replaced.add((tag,eq))
                    copy_tier(tier,role,tag,[],domestic if limit<0 else domestic[:limit+1],'gap',result)
                elif collecting:
                    early.append(tier)

    return [(card, rule) for card, rule in pending
            if card.get('inherit_kind') not in ('gap','early') or
            (rule.get('countries'),card['equipment']) not in replaced] + result


def copy_tier(tier, role, tag, current, sources, kind, result):
    eq = tier['equipment']
    seen = {signature(c,r) for c,r in current}
    # Explicit native modes and managed filtering may not overlap at one destination.
    modes = {r.get('mode','managed')=='managed' for _,r in current}
    ceiling = min((weight(c,r) for c,r in current if r.get('mode','managed')=='managed'),default=None)
    for index, bucket in enumerate(sources):
        for card,rule in bucket:
            managed = rule.get('mode','managed')=='managed'
            key = signature(card,rule)
            if key in seen or (modes and managed not in modes):
                continue
            modes.add(managed)
            seen.add(key)
            target = dict(rule,countries=tag,equipment=eq)
            for field in ('groups','exclude'):
                target.pop(field,None)
            copy = dict(card, equipment=eq, role=role, technology=tier['technology'],
                        year=tier['year'], inherited_from=card['equipment'],
                        inherit_kind='history' if index else kind)
            if managed:
                rank = weight(card,rule)
                if ceiling is not None:
                    rank = min(rank,ceiling-Decimal('0.01'))
                if rank < 1000:
                    raise ValueError(f'{tag}/{eq} 继承模型权重不足，请调整分配')
                ceiling = rank
                copy['weight'] = copy['iconWeight'] = format(rank,'.2f')
                if copy.get('separate_icon') and Decimal(str(copy['iconWeight']))>rank:
                    copy['iconWeight'] = copy['weight']
            result.append((copy,target))
