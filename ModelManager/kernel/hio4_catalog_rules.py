"""Conservative, host-independent catalog grouping and display order."""
from collections import defaultdict
import re
from hio4_designation import spelling, SEPARATOR

def canonical(value):
    return re.sub(SEPARATOR,'',spelling(value or '')).casefold()

def natural(value):
    return tuple((0,int(part)) if part.isdigit() else (1,part.casefold())
                 for part in re.split(r'(\d+)',value or ''))

def start(row):
    rec=row.get('registration_record') or {}
    for value in (row.get('sort_year_override'),row.get('first_service_year'),
                  rec.get('UTT原年'),rec.get('科技年'),rec.get('装备年')):
        if str(value).isdigit() and 0<int(value)<10000:return int(value)
    return 10**9

def series_key(f):
    return canonical(f.get('series_name') or f.get('name_en') or f.get('name_zh'))

def family_names(f):
    label = (f.get('series_family_label') or '').strip() or f.get('name_en') or f.get('name_zh')
    return series_key(f), canonical(label)


def merge_families(state, touched=None, preferred=()):
    """Merge only equal IV + V paths, retaining every distinct model and binding."""
    from hio4_tier_plan import project_plan,identity
    from hio4_host_profiles import host
    from hio4_family_sync import family_scope
    members=defaultdict(list)
    targets=defaultdict(set)
    for d in state.get('deployments',[]):
        if not d.get('deleted'):targets[d['model_uid']].add(d['game_tag'])
    for m in state['models']:members[m['family_uid']].append(m)
    groups=defaultdict(list)
    for f in state['families']:
        fid=f['family_uid']
        group=members[fid]
        if f.get('deleted') or not f.get('country_uid'):continue
        bases=[m for m in group if m.get('is_base') and not m.get('deleted')]
        if len(bases)!=1:continue
        base=bases[0]
        scope=family_scope(f,base)
        names=family_names(f)
        if not all(names):continue
        # Unclassified drafts must have explicit labels to be combined automatically.
        if not scope[1][1] and not (f.get('manual_series') and f.get('series_family_label')):continue
        if any(family_scope(f,m)!=scope for m in group if not m.get('deleted')):continue
        groups[scope,names].append((f,base))
    moves={}
    plan=None
    routes={r['route_uid']:r.get('archetype') for r in state['routes']}
    for candidates in groups.values():
        if len(candidates)<2:continue
        if touched is not None and not any(f['family_uid'] in touched for f,b in candidates):continue
        if state['project'].get('export_mode')!='plugin' and sum(
                not m.get('deleted') and m.get('numbering_member',True)
                for f,b in candidates for m in members[f['family_uid']])>10:continue
        candidates.sort(key=lambda pair:(pair[0]['family_uid'] not in preferred,
                                        pair[0]['family_uid'] in (touched or ()),
                                        not pair[1].get('preferred_default'),start(pair[1]),
                                        pair[0]['family_uid']))
        winner,base=candidates[0]
        for f,other in candidates[1:]:
            old=f['family_uid']
            # Preserve independent defaults at their own technology even after
            # changing the family base. Explicit user pins always take priority.
            if plan is None:plan=project_plan(state) if targets else {}
            pins=[]
            for m in members[old]:
                if m.get('deleted'):continue
                role=routes.get(m.get('route_uid'))
                for tag in targets[m['model_uid']]:
                    tier=plan.get((m['model_uid'],tag,role),{})
                    prior=plan.get((base['model_uid'],tag,role),{})
                    preserve=m.get('preferred_default') or (tier.get('mode')=='host' and
                        tier.get('equipment')!=prior.get('equipment'))
                    if preserve and tier.get('equipment') and tier.get('technology'):
                        pins.append((m,role,identity(tier)))
            for m,role,tier in pins:
                m.setdefault('tech_choices',{}).setdefault(host(state['project']),{}).setdefault(role,tier)
            other.update(is_base=False,independent_variant_name=True)
            moves[old]=winner['family_uid']
            for m in members[old]:
                m['family_uid']=moves[old]
                if not m.get('independent_variant_name') and (base.get('name_en'),base.get('name_zh'))!=(other.get('name_en'),other.get('name_zh')):
                    m['independent_variant_name']=True
    if moves:
        state['families']=[f for f in state['families'] if f['family_uid'] not in moves]
        for icon in state.get('icons',[]):
            if icon.get('family_uid') in moves:icon['family_uid']=moves[icon['family_uid']]
    return moves

def chronology(state):
    """Return family and model sort keys without changing technical numbers."""
    families={f['family_uid']:f for f in state['families']}
    earliest=defaultdict(lambda:10**9)
    for m in state['models']:
        if not m.get('deleted'):
            fid=m['family_uid']
            earliest[fid]=min(earliest[fid],start(m))
    dates={};series_dates=defaultdict(lambda:10**9)
    for fid,f in families.items():
        key=(f.get('country_uid'),f.get('reality_role') or '',series_key(f))
        year=start(f) if f.get('sort_year_override') else min(start(f),earliest[fid])
        dates[fid]=(key,year)
        if not f.get('deleted'):series_dates[key]=min(series_dates[key],year)
    def family(f):
        fid=f['family_uid']
        key,year=dates[fid]
        return (series_dates[key],natural(key[-1]),str(key[0]),str(key[1]),year,
                f.get('same_year_order') or 0,natural(f.get('name_en')),fid)
    def model(m):
        f=families.get(m['family_uid'])
        return (family(f) if f else (),not m.get('is_base'),start(m),natural(m.get('name_en')),m['model_uid'])
    return family,model
