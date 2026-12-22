"""Consolidate classified appearances, preserving the original endpoint of every use."""
from collections import defaultdict
import json
import re

from physical_index import digest
from registration_groups import direct_sites, valid_tag, SIMPLE
from reality_knowledge import CATALOG, material_signature
from hio4_host_profiles import roles_by_id

REVIEWS = CATALOG.with_name('appearance_reviews.json')


def anchor(row):
    return next((e['entity'] for e in row.get('entity_chain', ()) if e.get('mesh')), None)


def sockets(row):
    return [(e.get('slot'), e.get('node'), e.get('target')) for e in row.get('attachments', ())]


def proof(rows):
    # Review authority is scoped to this appearance, exact participants and source evidence.
    return digest(['appearance-1', rows[0]['physical_id'], sorted(
        (r['entity'], r.get('pdxmesh'), anchor(r), sockets(r), r.get('model_key'),
         r['classification'].get('country'), r['classification'].get('role'),
         r['classification'].get('conflicts'), r.get('original_routes'), r.get('memberships'),
         r.get('special_projects'), sorted(a['entity'] for a in r.get('aliases', ())))
        for r in rows)])


def evidence_index():
    index = defaultdict(list)
    if CATALOG.is_file():
        for record in json.loads(CATALOG.read_text('utf-8-sig'))['records']:
            for fact in record['evidence']:
                index[fact['entity']].append((record, fact))
    return index


def confirmed(rows, roots, index, cache):
    facts = {}
    for row in rows:
        if row['entity'] not in index:
            continue
        try:
            signature = material_signature(row, roots, cache)
        except (OSError, ValueError, KeyError):
            continue
        for record, fact in index[row['entity']]:
            if (record['material'] == signature and fact['source'] == roots[-1].name
                    and fact['mesh'].casefold() in {(row.get('mesh_file') or '').casefold(),
                                                    (row['classification'].get('mesh') or '').casefold()}
                    and fact['asset'] == row['source']['file']
                    and fact['country'] == (row['classification'].get('country') or
                                            row['classification'].get('entity_tag') or 'GEN')):
                facts[record['id']] = record['role']
    return facts


def decide(rows, facts):
    """Only automatically join structural wrappers or a proven common clone owner."""
    countries = {r['classification'].get('country') for r in rows}
    if len(countries) != 1:
        return 'origin'
    country = countries.pop()
    if not country:
        tags = {r['classification'].get('entity_tag') for r in rows}
        if len(tags) == 1 and all(valid_tag(next(iter(tags)), r['classification']['users']) for r in rows):
            country = tags.pop()
    if not country or country == 'GEN':
        return 'unknown'
    if len({r.get('pdxmesh') for r in rows}) != 1:
        return 'mesh'
    routes = [route for r in rows for route in r.get('original_routes', ())]
    if any(route['kind'] not in SIMPLE for route in routes) or any(
            len({x[lang]['value'] for x in routes if (x.get(lang) or {}).get('level')=='型号'})>1
            for lang in ('zh','en')):
        return 'named'
    owners = {anchor(r) for r in rows}
    if None in owners:
        return 'owner'
    # Never treat a shared frame alone as an identity. Alternative definitions are
    # safe only for numbered levels of the exact same structural registration.
    if len(owners) > 1:
        stems = {re.sub(r'(_\d+)?(_alt_\d+)?_entity$', '', r['entity']) for r in rows}
        if not all(r.get('original_routes') or r['classification'].get('sprite_link')
                   or r['classification'].get('role_by') == 'source_key' for r in rows):
            return 'owner'
        if len(stems) != 1 and not all(re.search(r'_equipment_\d+_entity$',r['entity']) for r in rows):
            return 'owner'
    from scan_inference import tokens
    for r in rows:
        stem = r['entity'].removesuffix('_entity')
        stem = re.sub(r'_r(?:256|512|768|1024|2048|4096)$', '', stem)
        for e in r['memberships']:
            if e.get('kind') == 'equipment.visual_level' and e.get('visual_level'):
                stem = stem.removesuffix('_' + e['visual_level'])
        if any(e.get('kind') == 'unit.sprite' for e in r['memberships']) or r['classification'].get('sprite_link'):
            stem = re.sub(r'_\d+$', '', stem)
        if not set(tokens(stem)).issubset(set(tokens(anchor(r))) | set(tokens(r['pdxmesh'] or ''))):
            return 'designation'
    if len(set(facts.values())) == 1:
        return country, next(iter(facts.values())), 'knowledge'
    if len(owners)==1 and len(set(facts.values()))==0:
        # The original size-class airframe can serve multiple missions. Pick
        # one provisional catalog position and preserve every game's use below.
        match = re.search(r'_(light|medium|heavy)_plane(?:_\d+)?_entity$',next(iter(owners)))
        if match:
            default = dict(light='fighter', medium='medium_bomber', heavy='strategic_bomber')[match[1]]
            candidates = {r['classification'].get('role') for r in rows}
            if default in candidates and len(candidates-{None})>1:
                # A national template needs both its own designer pool and a
                # separate matching mission sprite. Size alone proves neither.
                family = dict(light='small',medium='medium',heavy='large')[match[1]]+'_plane_airframe'
                owner = next(iter(owners))
                if (any(r['entity']==owner and not r['classification'].get('conflicts') and
                        any(s['equipment']==family and s['tag']==country and
                            s.get('kind')=='graphic_db.models' for s in source_sites(r)) for r in rows)
                        and any(r['entity']!=owner and r['classification'].get('role')==default
                                and not r['classification'].get('conflicts') and
                                any(s['tag']==country and not s['equipment'] and s.get('kind')!='source_key'
                                    for s in source_sites(r)) for r in rows)):
                    return country, default, 'airframe'
                return country, default, 'provisional'
    if len(set(facts.values())) > 1 or any(r['classification'].get('conflicts') for r in rows):
        return 'conflict'
    roles = {r['classification'].get('role') for r in rows} - {None, ''}
    if len(roles) == 1:
        return country, roles.pop(), 'same'
    return 'roles'


def rank(r):
    return (not r.get('default_selected'), not bool(r.get('special_projects')),
            not bool(r.get('original_routes')), not bool(r.get('registration_group')),
            not bool(r.get('memberships')), r['entity'] != anchor(r), r['entity'])


def source_sites(row):
    group = row.get('registration_group')
    if group:
        return group['sites']
    sites = list(direct_sites(row))
    c = row['classification']
    tag = c.get('entity_tag')
    if (not sites and not row.get('memberships') and not row.get('original_routes')
            and not c.get('scopes') and c.get('role_by') == 'source_key'
            and valid_tag(tag, c.get('users',())) and row['entity'].startswith(tag+'_')
            and not re.search(r'_(?:communism|democratic|neutrality|fascism|AUTH|NEW)_',row['entity'],re.I)):
        sites.append(dict(entity=row['entity'],tag=tag,index=None,equipment='',technologies=[],
                          kind='source_key',sprite=row['entity'][4:].removesuffix('_entity')))
    return sites


def combine(rows, result, facts, key, prior_role=None):
    country, role, method = result
    main = min(rows, key=rank)
    aliases, sites = [], []
    uses = defaultdict(set)
    originals = {}
    previous = []
    for r in sorted(rows, key=rank):
        c = r['classification']
        originals[r['entity']] = dict(role=c.get('role'), country=c.get('country'), conflicts=c.get('conflicts'))
        previous.append((r['entity'],r.get('model_key')))
        for s in source_sites(r):
            sites.append(s)
            # Preserve per-recipient source uses separately from the one catalog role.
            if c.get('role') and not c.get('conflicts') and not s['equipment']:
                uses[s['tag']].add(c['role'])
        if r is not main:
            aliases.append({k:v for k,v in r.items() if k not in (
                'aliases','physical_files','runtime_dependencies','attached_to','registration_group')})
        aliases.extend(r.get('aliases', ()))
    group = dict(anchor=anchor(main) or main['entity'], country=country, role=role,
                 count=sum((r.get('registration_group') or {}).get('count',1) for r in rows),
                 users=sorted({s['tag'] for s in sites}), sites=sites,
                 uses={tag: sorted(values) for tag,values in uses.items()},
                 decision=method, proof=key, origins=originals, knowledge=sorted(facts))
    c = main['classification']
    for field in ('users','scopes','chains'):
        c[field] = sorted({v for r in rows for v in r['classification'].get(field, ())})
    if c.get('country') != country:
        c['country_by'] = 'appearance_'+method
    c.update(country=country, role=role, role_by='appearance_'+method)
    c.pop('conflicts',None)
    main.update(registration_group=group, aliases=aliases,
                model_key=digest(['appearance-1',key,previous,prior_role or role,country]),
                default_selected=any(r.get('default_selected') for r in rows))
    main.pop('host_tier',None)
    return main


def consolidate(catalog, roots, project, reviews=None):
    if reviews is None:
        reviews = json.loads(REVIEWS.read_text('utf8'))['records'] if REVIEWS.is_file() else {}
    roles = roles_by_id(project)
    index = evidence_index()
    cache, audit, removed = {}, {}, set()
    buckets = defaultdict(list)
    for r in catalog['rows']:
        if r.get('physical_id'):
            buckets[r['physical_id']].append(r)
    for visual, members in buckets.items():
        if len(members) < 2:
            continue
        rows = [r for r in members if not r.get('component_only')]
        item = audit[visual] = dict(count=len(members), units=len(rows), folded=0)
        if len(rows) < 2:
            item['reason'] = 'component'
            continue
        if any(r.get('status')!='resolved' or any(r.get(k) for k in ('component_users','auxiliary_refs',
                'special_modules','entry_confirmation','plugin_card','card_entry','design_references')) for r in rows):
            item['reason'] = 'protected'
            continue
        if any(sockets(r) != sockets(rows[0]) for r in rows):
            item['reason'] = 'attachment'
            continue
        key = proof(rows)
        item['proof'] = key
        facts = confirmed(rows, roots, index, cache)
        decision = decide(rows, facts)
        prior_role = None
        if not isinstance(decision, str) and decision[2]=='provisional':
            review = reviews.get(key, {})
            if (review.get('country')==decision[0] and review.get('role') in roles
                    and not review.get('split')):
                prior_role = decision[1]
                decision = decision[0],review['role'],'review'
        if isinstance(decision, str):
            item['reason'] = decision
            review = reviews.get(key)
            if not review:
                continue
            if review.get('split'):
                # Distinct variants can share geometry. Only consolidate their
                # own wrappers, never combine two independently named anchors.
                parts = defaultdict(list)
                for row in rows:
                    parts[anchor(row)].append(row)
                item['method'] = 'split'
                if len(parts)<2 or review.get('reason')=='no_shared_national_origin':
                    continue
                for owner, part in parts.items():
                    if len(part)<2 or not owner or review.get('role') not in roles or not review.get('country'):
                        continue
                    partkey = digest([key,owner])
                    result = review['country'],review['role'],'review'
                    main = combine(part,result,confirmed(part,roots,index,cache),partkey)
                    item.setdefault('leaders',[]).append(main['entity'])
                    item['folded'] += len(part)-1
                    removed.update(r['entity'] for r in part if r is not main)
                continue
            if not review.get('role'):
                continue
            decision = review['country'],review['role'],'review'
        else:
            item['reason'] = decision[2]
        if decision[1] not in roles:
            item['reason'] = 'missing_role'
            continue
        main = combine(rows,decision,facts,key,prior_role)
        if decision[2]=='review' and reviews[key].get('home_missions'):
            # A generic sprite may clone a national unit for a second mission.
            # Keep its original unscoped site and require a reviewed mission,
            # never infer a foreign country from a generic registration.
            g=main['registration_group']
            allowed=set(reviews[key]['home_missions'])
            for row in rows:
                mission=g['origins'][row['entity']]['role']
                if (mission not in allowed or mission not in roles or not row.get('memberships')
                        or row.get('original_routes') or not all(
                            e.get('kind')=='unit.sprite' and not e.get('country') for e in row['memberships'])):
                    continue
                g['uses'][g['country']]=sorted(set(g['uses'].get(g['country'],[]))|{mission})
        item.update(leader=main['entity'],country=decision[0],role=decision[1],method=decision[2],folded=len(rows)-1)
        removed.update(r['entity'] for r in rows if r is not main)
    catalog['rows'] = [r for r in catalog['rows'] if r['entity'] not in removed]
    catalog['appearance_review'] = audit
    groups = [r['registration_group'] for r in catalog['rows'] if r.get('registration_group')]
    summary = catalog['registration_summary']
    summary.update(folded=summary['folded']+len(removed), groups=len(groups),
                   foreign=sum(len(set(g['users'])-{g['country']}) for g in groups),
                   sites=sum(len(g['sites']) for g in groups), appearance_folded=len(removed))
    catalog['selected_entries'] = [dict(entity=r['entity']) for r in catalog['rows'] if r['default_selected']]
