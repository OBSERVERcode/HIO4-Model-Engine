"""Scan-only classification. Never run on load, host transition or binding refresh."""
import re
from collections import defaultdict
from pathlib import Path

from hio4_host_profiles import PROFILES, host, roles_by_id

# A default has meaning only in its own source registration's candidate set.
DEFAULTS = {
    'mothership_equipment':'flying_carrier','small_plane_cas_airframe':'cas',
    'transport_helicopter_equipment':'transport_helicopter', 'helicopter_airframe':'utility_helicopter',
    'motorized_rocket_equipment':'mlrs', 'amphibious_mechanized_equipment':'amphibious_apc',
    'ship_hull_carrier':'fleet_carrier', 'ship_hull_heavy':'battleship', 'ship_hull_submarine':'submarine',
    'small_plane_airframe':'fighter', 'cv_small_plane_airframe':'carrier_fighter',
    'medium_plane_airframe':'medium_bomber', 'large_plane_airframe':'heavy_bomber',
    'light_tank_chassis':'light_tank', 'medium_tank_chassis':'medium_tank',
    'heavy_tank_chassis':'heavy_tank', 'modern_tank_chassis':'mbt',
}
PLANE = {'light_plane':'fighter','medium_plane':'medium_bomber','heavy_plane':'heavy_bomber'}
# Keep discriminating series (M4A1 vs M4A3), strip terminal letters only for
# a secondary family match (Mi4T vs Mi4). No substring or edit-distance guesses.
DESIGNATION = re.compile(r'(?<![a-z0-9])([a-z]{1,7})[-_ ]?(\d{1,4})([a-z]+\d+)?([a-z]*)(?![a-z0-9])')
EXCLUDE = set('mod mk mark alt var gfx geo md gen tank armor light heavy medium modern fighter bomber mesh gun turret hull level lod plane missile rifle vehicle truck motor engine unit skin camo type model tex texture version body track wheel node part anim diffuse'.split())
TRUSTED = {'direct_equipment','visual_level','sprite','pool','equipment','unit_need','sub_units','source_key','mesh_key','directory','attach_slots'}


def tokens(value):
    for prefix,number,series,tail in DESIGNATION.findall(value.lower()):
        if prefix in EXCLUDE or number=='0' or (len(prefix)==1 and prefix in 'prv' and len(number)==1):
            continue
        root=prefix+number+series
        yield root+tail,root


def identity(model):
    inv=model.get('source_inventory',{})
    c=inv.get('classification',{})
    mesh=Path(c.get('mesh',''))
    keys=set()
    for value in (model.get('source_entity',''),inv.get('pdxmesh') or '',mesh.stem,mesh.parent.name):
        keys.update(tokens(value))
    # Paint may corroborate a designation but cannot make a shared hull a new anchor.
    paint={t for p in c.get('paint',[]) for t in tokens(Path(p).stem)}
    return keys,paint


def anchors(models,roles):
    index=defaultdict(lambda:defaultdict(set))
    for m in models:
        inv=m.get('source_inventory',{})
        c=inv.get('classification',{})
        role=m.get('reality_role')
        if m.get('deleted') or role not in roles or inv.get('component_only') or m.get('additional_roles'):continue
        reviewed=m.get('role_origin') in ('manual','ai_review')
        if not reviewed and (c.get('conflicts') or c.get('role_by') not in TRUSTED
                             or c.get('role')!=role or m.get('classification_record',{}).get('tentative')):continue
        # A type label appended to an arbitrary code is not an independent
        # seed. Require registration, manual confirmation or physical support.
        keys,_=identity(m)
        if not reviewed and c.get('role_by') in ('source_key','mesh_key','directory') and not inv.get('memberships'):
            keys &= set(tokens(Path(c.get('mesh','')).stem))
        for exact,root in keys:
            for key in {exact,root}:
                index[key][role].add(m.get('source_entity') or m.get('name_en',''))
    return index


def family_match(m,index):
    keys,paint=identity(m)
    hits=defaultdict(set)
    matched=set()
    for full,root in keys or paint:
        key=full if full in index else root
        if key not in index:continue
        matched.add(key)
        for role,names in index[key].items():hits[role].update(names)
    return hits,sorted(matched),bool(keys)


def reverse_index(state,routes,roots):
    """Active project overrides apply only to its own profile."""
    from hio4_portable import workshop_host
    from hio4_model_import import UTT_WORKSHOP_ID
    known={UTT_WORKSHOP_ID:'utt',**{str(workshop_host(k)[1]):k for k in PROFILES if k not in ('utt','vanilla')}}
    current=host(state['project'])
    profile=next((known[Path(p).name] for p in reversed(roots) if Path(p).name in known),current)
    reverse=defaultdict(set)
    if profile==current:
        for r in routes:reverse[r.get('archetype')].update(r.get('reality_roles',[]))
    else:
        config=PROFILES[profile]
        for role,keys in config.get('links',{}).items():
            for key in keys:reverse[key].add(role)
        for route in config['routes']:
            for role in route.get('reality_roles',[]):
                if role not in config.get('links',{}):reverse[route['archetype']].add(role)
    return profile,reverse


def infer_batch(state,routes,previous=(),roots=()):
    roles=roles_by_id(state['project'])
    profile,reverse=reverse_index(state,routes,roots)
    models=state['models']
    # Freeze the complete index before matching. Neither order nor duplicate
    # aliases can turn a prediction into an independent vote.
    index=anchors([*previous,*models],roles)
    for m in models:
        inv=m['source_inventory']
        c=inv.get('classification',{})
        if inv.get('component_only'):continue
        if m.get('reality_role') or inv.get('plugin_card'):
            continue
        if inv.get('auxiliary_refs') and not inv.get('memberships'):continue
        refs=list(m.get('reference_game_positions',[]))
        # Also read source keys not recognized by the active destination.
        for e in inv.get('memberships',[]):
            for raw in (e.get('archetype'),e.get('equipment')):
                if not raw:continue
                key=raw if raw in reverse else re.sub(r'_\d+$','',raw)
                if reverse.get(key) and key not in refs:refs.append(key)
        linked={role for k in refs for role in reverse.get(k,()) if role in roles}
        original=set(c.get('candidates',[])) & roles.keys()
        # A geometry hint is not independent support for its own model family.
        # Keep it in the review evidence, never enable a role from it alone.
        corroborated=original if not c.get('linked_mesh') else set()
        name=m['source_entity'].lower()
        plane=next((v for k,v in PLANE.items() if re.search(r'(?:^|_)'+k+r'(?:_|$)',name) and v in roles),None)
        usage='cas' if re.search(r'(?<=\d)cas(?:_|$)',name) and 'cas' in roles else None
        hits,keys,physical=family_match(m,index)
        if hits and not linked and (re.search(r'_(left|right|idle|hand)(?:_|$)',m['source_entity'],re.I)
                or not inv.get('pdxmesh') and not c.get('mesh')):
            hits,keys={},[]
        allowed=linked & original or linked or original
        family=hits.keys() & allowed if allowed else set(hits)
        candidates=sorted(linked|original|hits.keys())
        if not linked and not hits and not corroborated and not plane:continue
        if not linked and not corroborated and plane:
            candidates=sorted(set(candidates)|{plane})
        if usage and hits:candidates=sorted(set(candidates)|{usage})
        if not candidates:continue
        record=dict(source_host=profile,source_keys=refs,candidates=candidates)
        if hits:
            record.update(designations=keys,anchors={r:sorted(names)[:3] for r,names in sorted(hits.items())})
        if linked and original and not linked & original:
            c.setdefault('conflicts',{})['registration']=sorted(linked|original)
        if hits and allowed and not family:
            c.setdefault('conflicts',{})['designation']=sorted(hits.keys()|allowed)
        role=None
        tentative=True
        if usage and hits and not linked and not corroborated:
            role=usage
            method='source_default'
            if usage not in hits:c.setdefault('conflicts',{})['designation']=sorted(set(hits)|{usage})
        elif len(family)==1 and physical and (len(hits)==1 or allowed):
            role=next(iter(family))
            method='model_family'
            tentative=not (role in linked or role in corroborated or len(hits[role])>=2)
        elif len(linked)==1:
            role=next(iter(linked))
            method='source_host'
            tentative=len(refs)>1
        elif not linked and not corroborated and plane:
            role=plane
            method='source_default'
            if original and role not in original:c.setdefault('conflicts',{})['designation']=sorted(original|{role})
        elif len(allowed)==1 and (linked or corroborated):
            role=next(iter(allowed))
            method='source_candidate'
        elif allowed:
            # Prefer a registered generic chassis to its specialist derivatives.
            defaults=[v for k,v in DEFAULTS.items() if k in refs and v in allowed]
            if plane not in allowed:plane=None
            if 'fighter' in defaults and 'carrier_fighter' in defaults:plane='fighter'
            if 'attack_helicopter' in allowed and 'helicopter_cas_airframe' in refs:plane='attack_helicopter'
            role=plane or (defaults[0] if len(set(defaults))==1 else None)
            method='source_default'
        # Paint-only evidence always needs review.
        if not role and len(hits)==1 and not allowed:
            role=next(iter(hits))
            method='model_family'
        if not role and len(hits)>1 and not allowed:
            c.setdefault('conflicts',{})['designation']=sorted(hits)
        m['reality_candidates']=c['candidates']=candidates
        m['classification_record']=record
        if not role:continue
        majors={n.partition('_')[0] for n in c.get('numbers',[])}
        if majors and roles[role]['major'] not in majors:
            c.setdefault('conflicts',{})['major']=sorted(majors|{roles[role]['major']})
        record.update(method=method,suggested=role,tentative=tentative or bool(c.get('conflicts')))
        c.update(role=role,role_by=method)
        m.update(reality_role=role,role_origin='local')
        inv['classification']=c
    # Keep evidence needed to reconstruct review status in the portable
    # catalog itself, even when a future reader cannot load host settings.
    for m in models:
        c=m['source_inventory'].get('classification',{})
        record=m.setdefault('classification_record',{})
        record.setdefault('source_host',profile)
        record.setdefault('source_keys',m.get('reference_game_positions',[]))
        if c.get('conflicts'):record['conflicts']=c['conflicts']
        if c.get('role_by'):record.setdefault('method',c['role_by'])


def review_queue(models):
    for m in models:
        if m.get('deleted'):continue
        record=m.get('classification_record',{})
        conflicts=record.get('conflicts') or m.get('source_inventory',{}).get('classification',{}).get('conflicts',{})
        pending=not m.get('reality_role')
        reviewed=not pending and m.get('role_origin') in ('manual','ai_review')
        if reviewed:conflicts={k:v for k,v in conflicts.items() if k in ('country','country_by')}
        tentative=bool(record.get('tentative') and not reviewed and not pending)
        if pending or conflicts or tentative:
            yield dict(entity=m['source_entity'],unclassified=pending,conflicts=conflicts,tentative=tentative,
                       role=m.get('reality_role'),candidates=m.get('reality_candidates',[]),
                       method=record.get('method'),model_uid=m['model_uid'])
