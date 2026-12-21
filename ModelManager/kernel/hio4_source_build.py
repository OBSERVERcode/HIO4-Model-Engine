"""Catalog binding identifiers only. No legacy mod generation."""
import json,re
from pathlib import Path
from hio4_host_profiles import EXTENDED
def identifier(value):
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',value):
        raise ValueError('Invalid semantic identifier: '+value)
    return value


ROUTE_SPECS = {
    'tank': ('medium_tank_chassis', 'medium_tank_chassis_0', 'medium_armor', 'MT'),
    'light_tank': ('light_tank_chassis', 'light_tank_chassis_0', 'light_armor', 'LT'),
    'modern_tank': ('modern_tank_chassis', 'modern_tank_chassis_1', 'modern_armor', 'MBT'),
    'infantry': ('infantry_equipment', 'infantry_equipment_3', 'infantry', 'INF'),
    'helicopter': ('helicopter_equipment', 'helicopter_equipment_1', 'helicopter_brigade', 'H_ATK'),
}
EXISTING_NATIVE = json.loads((Path(__file__).parent/'templates/existing_native_named.json').read_text('utf-8'))
ROUTE_SPECS.update({key:(r['archetype'],r['parent'],r['sprite'],r['position']) for key,r in EXISTING_NATIVE.items()})

for profile in json.loads((Path(__file__).resolve().parents[1]/'shared/host_profiles.json').read_text('utf8')).values():
    for row in profile['routes']:
        role=row.get('archetype')
        if role:
            ROUTE_SPECS.setdefault('official_'+role,(role,row.get('parent',''),row.get('sprite',''),row.get('code','')))
for filename in ('vanilla_positions.json','utt_positions.json'):
    for role,spec in json.loads((Path(__file__).resolve().parents[1]/'shared'/filename).read_text('utf8')).items():
        tiers=spec.get('tiers') or [{}]
        ROUTE_SPECS.setdefault('official_'+role,(role,tiers[0].get('equipment',''),spec.get('sprite',''),role.upper()))
ROUTE_BY_ARCHETYPE = {spec[0]: route for route, spec in reversed(ROUTE_SPECS.items())}
ROUTE_BY_PARENT = {spec[1]: route for route, spec in reversed(ROUTE_SPECS.items())}


SOURCE_TYPE_ALIASES = {
    'small_plane_fighter_airframe': 'small_plane_airframe',
    'cv_small_plane_fighter_airframe': 'cv_small_plane_airframe',
    'fighter_equipment': 'small_plane_airframe',
    'cv_fighter_equipment': 'cv_small_plane_airframe',
}


def route_for_equipment(equipment, discovered=None):
    if not isinstance(equipment, str):
        return None
    key = equipment.lower()
    archetype = re.sub(r'_\d+$', '', key)
    return (ROUTE_BY_ARCHETYPE.get(key) or ROUTE_BY_PARENT.get(key)
            or ROUTE_BY_ARCHETYPE.get(SOURCE_TYPE_ALIASES.get(archetype, archetype))
            or (discovered or {}).get(key))


# Target-only bindings must not extend the source scanner's global sprite aliases.
TARGET_SPECS={}
TARGET_IDS={r['route_uid']:r['archetype'] for profile in EXTENDED.values() for r in profile['routes']}
for profile in EXTENDED.values():
    routes={r['archetype']:r for r in profile['routes']}
    for family,info in profile['positions'].items():
        if family in ROUTE_BY_ARCHETYPE or not info['tiers']:continue
        TARGET_SPECS['official_'+family]=(family,info['tiers'][0]['equipment'],info['sprite'],
                                         routes.get(family,{}).get('code',family.upper()))


def binding_spec(binding):
    key = binding.get('route')
    if key in TARGET_SPECS:return TARGET_SPECS[key]
    if key in ROUTE_SPECS:
        return ROUTE_SPECS[key]
    config = binding.get('template')
    if isinstance(config, dict) and config.get('archetype') and key == 'custom_' + config['archetype']:
        return tuple(identifier(config[field]) for field in ('archetype', 'parent', 'sprite', 'position'))
    raise ValueError('装备绑定不受支持：' + str(key))


def project_binding(route):
    archetype = route.get('archetype')
    key = ROUTE_BY_ARCHETYPE.get(archetype)
    if not key and archetype and 'official_'+archetype in TARGET_SPECS and (
            route.get('official_catalog_key') or TARGET_IDS.get(route['route_uid'])==archetype):
        key='official_'+archetype
    binding = {'route': key or 'unsupported:' + str(archetype), 'route_uid': route['route_uid']}
    if (not key or (key.startswith('official_') and route.get('configuration_status')=='custom')) and (template := route.get('named_template')):
        binding.update(route='custom_' + archetype, template={**template, 'position': route['code']})
    return binding


def model_bindings(model):
    bindings = model.get('equipment_bindings')
    if bindings is None:
        bindings = [{'route': model.get('route')}]
    if not bindings:
        raise ValueError('至少选择一条装备绑定')
    routes = [b.get('route') for b in bindings]
    if len(set(routes)) != len(routes):
        raise ValueError('装备绑定重复')
    for binding in bindings:
        binding_spec(binding)
    return bindings

