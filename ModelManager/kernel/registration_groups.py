"""Fold proven registrations, keeping source evidence separate from host projections."""
from collections import defaultdict
import json
import re

from physical_index import digest

SIMPLE = {'equipment.visual_level', 'graphic_db.models'}
FILTERS = {'limit', 'sub_units', 'ideologies', 'cultures', 'sequence', 'unsupported'}


def direct_sites(row):
    """Do not turn a scoped pool, dynamic tag or technology grant into a deployment."""
    routes = row.get('original_routes', ())
    known = set(row.get('classification', {}).get('users', ()))
    for route in routes:
        tag = route.get('scope')
        if route['kind'] not in SIMPLE or not valid_tag(tag, known):
            continue
        link = row['memberships'][route['index']]
        pool = link.get('pool') or {}
        if route['kind'] == 'graphic_db.models' and (not route.get('native') or
                any(pool.get(k) for k in FILTERS) or pool.get('models') != [row['entity']]):
            continue
        eq = route['equipment']
        tech = sorted({row['memberships'][i]['technology'] for i in route['context']
                       if row['memberships'][i].get('kind') == 'technology.enable_equipments'
                       and row['memberships'][i].get('technology')})
        yield dict(tag=tag, equipment=eq, technologies=tech, entity=row['entity'],
                   kind=route['kind'], index=route['index'])
    if not routes:
        c = row.get('classification', {})
        if c.get('sprite_link') and not row.get('memberships') and valid_tag(c.get('entity_tag'), known):
            yield dict(tag=c['entity_tag'], equipment='', technologies=[], entity=row['entity'],
                       sprite=c['sprite_link']['sprite'], index=None)
        for item in (row, *row.get('aliases', ())):
            # A pure sprite may carry its only country evidence in the source
            # classifier. Use the alias's own proof, never the union of tags.
            info=item.get('sprite_evidence',{})
            tag=info.get('entity_tag')
            if (info.get('sprite_link') and not info.get('scopes') and not item.get('memberships')
                    and valid_tag(tag,info.get('users',())) and item['entity'].startswith(tag+'_')):
                yield dict(tag=tag,equipment='',technologies=[],entity=item['entity'],
                           sprite=info['sprite_link']['sprite'],index=None)
            for i, e in enumerate(item.get('memberships', ())):
                if e.get('kind') == 'unit.sprite' and valid_tag(e.get('country'), known):
                    yield dict(tag=e['country'], equipment='', technologies=[], entity=item['entity'], index=i)


def valid_tag(tag, known):
    return tag in known and tag != 'GEN' and re.fullmatch('[A-Z][A-Z0-9]{2}', tag or '') and not re.fullmatch('D[0-9]{2}', tag)


def eligible_key(row, protected):
    from scan_inference import tokens
    c = row.get('classification', {})
    if (not row.get('physical_id') or row.get('status') != 'resolved' or not row.get('model_key')
            or not c.get('role') or not c.get('country') or c['country'] == 'GEN' or c.get('conflicts')
            or any(row.get(k) for k in ('component_only','component_users','auxiliary_refs',
                    'special_projects','special_modules','entry_confirmation','plugin_card','card_entry','design_references'))
            or any(r['entity'] in protected for r in (row,*row.get('aliases', ())))):
        return
    chain = row.get('entity_chain', ())
    if not chain or chain[-1].get('clone'):
        return
    # The actual mesh owner distinguishes a retargeted clone from its old base.
    anchor = next((d['entity'] for d in chain if d.get('mesh')), None)
    if not anchor:
        return
    # The same borrowed mesh can stand in for two specifically named vehicles.
    # A designation may veto a merge, never establish a new one.
    stem = row['entity'].removesuffix('_entity')
    for e in row['memberships']:
        if e.get('kind') == 'equipment.visual_level' and e.get('visual_level'):
            stem = stem.removesuffix('_' + e['visual_level'])
    named = set(tokens(stem))
    if named and not named.issubset(set(tokens(anchor)) | set(tokens(row.get('pdxmesh') or ''))):
        return
    routes = row.get('original_routes', ())
    if any(r['kind'] not in SIMPLE or any((r.get(lang) or {}).get('level') == '型号'
           for lang in ('zh','en')) for r in routes):
        return
    if not routes and not c.get('sprite_link') and not any(e.get('kind') == 'unit.sprite' for e in row['memberships']):
        return
    sockets = tuple((e.get('slot'),e.get('node'),e['target']) for e in row.get('attachments',()))
    return row['physical_id'], c['country'], c['role'], anchor, row['pdxmesh'], sockets


def sprite_aliases(row):
    """Recover recipients of an already collapsed sprite, without merging any models.

    A knowledge record can protect the leader and its alias list from new folds.
    It must not hide countries explicitly attached to those same aliases.
    """
    c = row.get('classification', {})
    return (row.get('aliases') and row.get('model_key') and row.get('physical_id')
            and row.get('status') == 'resolved' and c.get('country') not in (None, '', 'GEN')
            and c.get('role') and not c.get('conflicts')
            and not any(row.get(k) for k in ('component_only','component_users','auxiliary_refs',
                'special_projects','special_modules','entry_confirmation','plugin_card','card_entry','design_references'))
            and all(not item.get('original_routes') and item.get('memberships')
                    and all(e.get('kind') == 'unit.sprite' for e in item['memberships'])
                    for item in (row, *row['aliases'])))


def fold(catalog):
    from reality_knowledge import CATALOG
    protected = set()
    if CATALOG.is_file():
        for record in json.loads(CATALOG.read_text('utf-8-sig'))['records']:
            protected.update(f['entity'] for f in record['evidence'])
    rows = catalog['rows']
    buckets = defaultdict(list)
    for row in rows:
        key = eligible_key(row, protected)
        if key:
            buckets[key].append(row)
    removed = set()
    for key, members in buckets.items():
        if len(members) < 2:
            continue
        _, country, role, anchor, _, _ = key
        # Keep complex registrations on the editable leader. Never bury a second
        # conditional pool or manual native/managed conversion in an alias.
        pools = [r for r in members if any(x['kind']=='graphic_db.models' for x in r['original_routes'])]
        pool_names = {r['entity'] for r in pools}
        simple = [r for r in members if r['entity'] not in pool_names]
        def rank(r):
            return (r['entity'] != anchor, country not in r['classification']['users'], r['entity'])
        if pools:
            main = min(pools, key=rank)
            for row in pools:
                if row is main:
                    continue
                if len(list(direct_sites(row))) == len(row['original_routes']):
                    simple.append(row)
        else:
            main = min(simple, key=rank)
        others = [r for r in simple if r is not main and list(direct_sites(r))]
        if not others:
            continue
        group = [main, *sorted(others, key=rank)]
        sites = [site for row in group for site in direct_sites(row)]
        users = sorted({s['tag'] for s in sites})
        if not users:
            continue
        old_keys = sorted(r['model_key'] for r in group)
        main['model_key'] = digest(['registration-v1', key, old_keys])
        main['registration_group'] = dict(anchor=anchor, country=country, role=role, users=users,
                                         sites=sites, count=len(group))
        c = main['classification']
        for field in ('users', 'scopes', 'chains'):
            c[field] = sorted({v for r in group for v in r['classification'].get(field, ())})
        for other in others:
            aliases = main.setdefault('aliases', [])
            aliases.append({k:v for k,v in other.items() if k in (
                'entity','source','source_relinks','memberships','original_routes','pdxmesh','mesh_file',
                'entity_chain','inherited_visual','classification','relation','model_key','physical_id','attachments')})
            aliases.extend(other.get('aliases', ()))
            removed.add(other['entity'])
    catalog['rows'] = [r for r in rows if r['entity'] not in removed]
    # Existing sprite aliases and single entities with several exact entries
    # need the same projection, even if they have no additional clones.
    for row in catalog['rows']:
        if row.get('registration_group') or not (sprite_aliases(row) or eligible_key(row, protected)):
            continue
        sites = list(direct_sites(row))
        users = sorted({s['tag'] for s in sites})
        if len({(s['tag'],s['equipment']) for s in sites}) < 2:
            continue
        c = row['classification']
        row['registration_group'] = dict(anchor=row['entity'], country=c['country'], role=c['role'],
                                         users=users, sites=sites, count=1)
    groups = [r['registration_group'] for r in catalog['rows'] if 'registration_group' in r]
    catalog['registration_summary'] = dict(folded=len(removed), groups=len(groups),
        foreign=sum(len(set(g['users'])-{g['country']}) for g in groups),
        sites=sum(len(g['sites']) for g in groups))
    catalog['selected_entries'] = [dict(entity=r['entity']) for r in catalog['rows'] if r['default_selected']]


def projection(model, selected, tiers, extra_routes, by_role=None):
    """Build a per-host, per-recipient projection. Never change the saved real role."""
    group = active_group(model)
    if not group:
        return
    targets = defaultdict(lambda: defaultdict(set))
    allowed = {r['archetype'] for r in selected if r.get('archetype')}
    # Source classifications describe the original missions. Resolve each
    # against this host independently, without adding catalog roles to the model.
    scoped = {}
    for tag, missions in group.get('uses', {}).items():
        if not extra_routes:
            continue
        choices = {r['archetype'] for use in missions for r in (by_role or {}).get(use, ())
                   if r.get('archetype') in extra_routes and r['archetype'] in tiers.families}
        if choices:
            scoped[tag] = sorted(choices)
    pending = []
    # A second-stage group may itself contain hundreds of visual-level
    # aliases. The site references that alias, not its former group leader.
    origins = dict(group.get('origins', {}))
    if origins:
        for alias in model['source_inventory'].get('aliases', ()):
            if alias.get('classification'):
                origins.setdefault(alias['entity'],alias['classification'])
    for index,site in enumerate(group['sites']):
        if not site['equipment']:
            if site.get('kind')=='source_key':pending.append(index)
            continue
        # A sprite/level collision with an unrelated chassis is not an equipment assignment.
        pool = site.get('kind') == 'graphic_db.models'
        origin = origins.get(site.get('entity'), {})
        source_roles = (by_role or {}).get(origin.get('role'), ()) if not origin.get('conflicts') else ()
        options = [(role,pin) for role,tech,pin in tiers.get(site['equipment'], ())
                   if (role in allowed or role in extra_routes and
                       (pool or any(r.get('archetype') == role for r in source_roles)))
                   and (not site['technologies'] or tech in site['technologies'])]
        if len(options) == 1:
            role, pin = options[0]
            targets[site['tag']][role].add(pin)
        else:
            pending.append(index)
    from registration_match import reconcile
    decisions, unmatched = reconcile(model,group,tiers,allowed,extra_routes,targets,scoped,pending)
    extra = sorted(({role for choices in targets.values() for role in choices} |
                    {role for choices in scoped.values() for role in choices}) - allowed)
    return dict(role=group['role'], extra=extra, scoped=scoped, resolutions=decisions,
                unmatched=[list(x) for x in sorted(unmatched)],
                targets={tag:{role:sorted(pins) for role,pins in choices.items()}
                                           for tag,choices in targets.items()})


class TierIndex(defaultdict):
    def __init__(self,host=None):
        super().__init__(set)
        from hio4_host_profiles import PROFILES
        self.host=host
        self.aliases=PROFILES.get(host,{}).get('tier_aliases',{})
        self.by_tech=defaultdict(set)
        self.dated=defaultdict(lambda:defaultdict(set))
        self.families = set()


def tier_index(host):
    from hio4_tier_plan import catalog, identity
    index = TierIndex(host)
    for role, data in catalog(host).items():
        for tier in data.get('tiers', ()):
            index.families.add(role)
            index.by_tech[role,tier['technology']].add(identity(tier))
            index.dated[role][tier['year']].add(identity(tier))
            index[tier['equipment']].add((role,tier['technology'],identity(tier)))
    return index


def active_group(model):
    group = (model.get('source_inventory') or {}).get('registration_group')
    if (group and model.get('is_base',True)
            and (group['role']==model.get('reality_role') or all(not s['equipment'] for s in group['sites']))
            and not model.get('source_mesh_override')
            and not model.get('original_choices') and not model.get('target_family_uid')):
        return group


def bind_icons(model, family, graph, registrar, host):
    """Only exact, unambiguous designer pairings may override this country's tier."""
    from hio4_source_icons import generic_game_icon, resolve_designer_icon
    inv=model['source_inventory']
    targets=model.get('registration_links',{}).get(host,{}).get('targets',{})
    rows={r['entity']:r for r in (inv,*inv.get('aliases',()))}
    pairs=defaultdict(dict)
    for site in inv['registration_group']['sites']:
        tag,eq=site['tag'],site['equipment']
        if not eq or tag not in targets:continue
        row=rows[site['entity']]
        e=row['memberships'][site['index']]
        if not (e.get('pool') or {}).get('paired') or not e.get('icon'):continue
        for role,pins in targets[tag].items():
            if any(pin.endswith('/'+eq) for pin in pins):
                pairs[tag,role,eq][e['icon']]=e
    count=0
    for (tag,role,eq),choices in pairs.items():
        if len(choices)!=1:continue
        token,e=next(iter(choices.items()))
        try:
            info=resolve_designer_icon(graph,token)
        except (ValueError,OSError):
            continue
        if not generic_game_icon(graph,info) and registrar.bind(model,family,tag,role,(info,e)):
            registrar.state['icons'][-1].update(equipment=eq,registration_only=True)
            count+=1
    return count
