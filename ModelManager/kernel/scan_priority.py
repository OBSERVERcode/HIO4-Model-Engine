"""Resolve ambiguous scan registrations without inventing model identities."""
import re
from collections import defaultdict
from hio4_host_profiles import GAME_LINKS, PROFILES, effective_routes, host, roles_by_id
from hio4_tier_plan import catalog

TANK_BASES = {size + '_tank_chassis' for size in ('light', 'medium', 'heavy', 'super_heavy', 'modern')}


def primary_families(keys, profile, memberships):
    """A shared tech alone is insufficient (e.g. three basic chassis in 1918)."""
    if len(keys) < 2:
        return set()
    tiers = catalog(profile)
    explicit = {e.get('equipment') for e in memberships if not e.get('inherited')}
    def levels(key):
        rows = tiers.get(key, {}).get('tiers', [])
        pinned = [r for r in rows if r['equipment'] in explicit]
        return rows if key in explicit or not pinned else pinned
    owners = {(r['technology'], r['equipment']): k for k in keys for r in levels(k) if r.get('technology')}
    primary = set()
    for key in keys:
        # Vanilla lists the branch itself as base. Verify the parent equipment
        # at the same tech and tier, including the carrier/land distinction.
        parent = re.sub(r'_tank_(?:artillery|destroyer|aa|flame|amphibious)_chassis$', '_tank_chassis', key)
        parent = re.sub(r'_plane_(?:cas|naval_bomber|suicide|fighter|scout_plane|maritime_patrol_plane)_airframe$', '_plane_airframe', parent)
        for row in levels(key):
            equipment = row['equipment']
            base = row.get('base') or equipment
            if base == equipment and parent != key and equipment.startswith(key + '_'):
                base = parent + equipment[len(key):]
            owner = owners.get((row.get('technology'), base))
            if owner and owner != key:
                primary.add(owner)
    return primary


def fill_roles(state, *, missing_only=False):
    """After verified knowledge. Also used on explicit request for existing drafts."""
    project = state['project']
    current = host(project)
    roles = roles_by_id(project)
    order = {role: i for i, role in enumerate(roles)}
    indices = {}
    count = 0
    for m in state['models']:
        inv = m.get('source_inventory', {})
        record = m.get('classification_record', {})
        previous = m.get('reality_role')
        if (m.get('deleted') or m.get('target_family_uid') or m.get('family_mode') == 'existing'
                or m.get('mapping_disabled') or m.get('routes_unlocked') or m.get('additional_roles')
                or m.get('role_origin') not in (None, 'local') or m.get('model_route_links')
                or inv.get('plugin_card') or inv.get('component_only') or record.get('knowledge')
                or inv.get('registration_group', {}).get('decision') or (previous and inv.get('special_projects'))
                or (inv.get('auxiliary_refs') and not inv.get('memberships'))):
            continue
        if previous and (missing_only or record.get('method') not in ('source_default', 'source_candidate', 'pool')):
            continue
        profile = record.get('source_host') or current
        if profile not in PROFILES:
            continue
        refs = record.get('source_keys') or m.get('reference_game_positions') or []
        if not refs:
            continue
        if profile not in indices:
            source = state if profile == current else dict(
                project={'model_import': {'host_kind': profile}}, routes=PROFILES[profile]['routes'] + state['routes'])
            index = defaultdict(dict)
            for route in effective_routes(source):
                for role in route['reality_roles']:
                    if role in roles:
                        index[route.get('archetype')][role] = route
            indices[profile] = index
        index = indices[profile]
        keys = list(dict.fromkeys(k for k in refs if index.get(k)))
        if not keys:
            continue
        main = primary_families(keys, profile, inv.get('memberships', []))
        overrides = project.get('role_links', {}).get(profile, {}) if profile == current else {}
        if previous and record.get('method') == 'pool' and not main and not any(
                role in overrides for k in keys for role in index[k]):
            continue
        five = TANK_BASES.issubset(keys)
        def rank(pair):
            key, role = pair
            link = GAME_LINKS.get(role, {})
            exact = link.get('mapping_status') == 'exact' and link.get('official_key') == key
            same_code = bool(roles[role].get('code')) and roles[role]['code'] == index[key][role].get('code')
            return (key not in main, role not in overrides, not exact,
                    not (five and key == 'modern_tank_chassis'), role != previous,
                    not same_code, keys.index(key), order[role])
        choices = sorted(((k, r) for k in keys for r in index[k]), key=rank)
        key, role = choices[0]
        if role == previous and not main:
            continue
        candidates = list(dict.fromkeys(r for _, r in choices))
        c = inv.setdefault('classification', {})
        reason = 'primary' if key in main else 'modern' if five and key == 'modern_tank_chassis' else 'mapping'
        record.update(source_host=profile, source_keys=refs, method='mapping_priority', priority=reason,
                      selected_key=key, candidates=candidates, suggested=role, tentative=True)
        if previous and role != previous:
            record['previous'] = previous
        if c.get('conflicts'):
            record['conflicts'] = c['conflicts']
        m.update(reality_role=role, role_origin='local', reality_candidates=candidates, classification_record=record)
        c.update(role=role, role_by='mapping_priority', candidates=candidates)
        count += 1
    return count
