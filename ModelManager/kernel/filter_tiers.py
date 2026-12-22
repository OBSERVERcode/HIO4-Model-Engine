"""Resolve F5 filtering against the active game's level-II routes at export."""
from collections import defaultdict
from hio4_host_profiles import effective_routes, host
from hio4_tier_plan import catalog


def policy(state):
    project = state['project']
    controls = project.get('plugin_controls',{})
    key = host(project)
    if not controls.get('multi027') or not controls.get('filter_enabled',True) or not (controls.get('hide_host',True) or controls.get('hide_official',True)):
        return None
    extended = key=='utt' and controls.get('utt_extended_only',True)
    groups = {'I/infantry':False} if key=='utt' else {}
    groups.update(controls.get('filter_groups',{}).get(key,{}))
    if not extended and all(groups.values()):
        return None
    routes = defaultdict(set)
    for route in effective_routes(state):
        if route.get('major_class') and route.get('subrange'):
            routes[route['archetype']].add(route['major_class']+'/'+route['subrange'])
    stock,active = catalog('vanilla'),catalog(key)
    # A derivative can be unlocked by another vanilla route (e.g. amphibious tanks).
    vanilla_tech = {t.get('technology') for route in stock.values() for t in route.get('tiers',())}
    # Derived chassis may have no official derivative route. Compare their base.
    owners = {t['equipment']:role for role,r in active.items() for t in r.get('tiers',())
              if t.get('equipment') and t.get('base')==t['equipment']}
    decisions = defaultdict(list)
    for role,route in active.items():
        for tier in route.get('tiers',()):
            eq = tier.get('equipment')
            if not eq:continue
            base = owners.get(tier.get('base'))
            baseline = stock.get(role,{}).get('tiers') or stock.get(base,{}).get('tiers',())
            maximum = max((t['year'] for t in baseline if t.get('year')),default=None)
            # Reused technology keys are protected, even if the host redates them.
            tech = tier.get('technology')
            later = bool(maximum and tech and tech not in vanilla_tech and (tier.get('year') or 0)>maximum)
            categories = sorted(routes[role])
            if not categories:reason='unknown'
            elif not all(groups.get(c,True) for c in categories):reason='category'
            elif extended and not later:reason='vanilla' if maximum else 'no_baseline'
            else:reason='eligible'
            decisions[eq].append(dict(role=role,groups=categories,technology=tech,year=tier.get('year'),
                                      vanilla_max=maximum,reason=reason))
    # Ambiguous mappings take the more protective decision.
    eligible = sorted(eq for eq,rows in decisions.items() if all(r['reason']=='eligible' for r in rows))
    return dict(host=key,extended=extended,eligible=eligible,decisions=dict(decisions))
