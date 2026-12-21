"""Compatibility of source registrations with installed equipment routes."""
import re

def shared_registration(role,targets):
    """Only established same-chassis or compound unit registrations are compatible."""
    def matches(target):
        m=re.fullmatch('(light|medium|heavy|modern)_(td|spg|spaa)',role)
        if m and target==m[1]+'_tank_chassis':return True
        if role=='fighter' and target=='jet_fighter_equipment':return True
        if role in ('fighter','interceptor') and target=='medium_plane_fighter_airframe':return True
        if role in ('cas','naval_bomber','carrier_naval_bomber','carrier_cas','carrier_fighter','fighter','dive_bomber','attack_aircraft','multirole'):
            return target in ('small_plane_airframe','cv_small_plane_airframe')
        if role in ('medium_bomber','light_bomber'):return target=='medium_plane_airframe'
        if role in ('attack_helicopter','asw_helicopter','ship_helicopter','utility_helicopter'):
            return target in ('helicopter_cas_airframe','helicopter_naval_airframe','helicopter_airframe','transport_helicopter_equipment')
        if role in ('atgm_vehicle','tank_destroyer') and target in ('modern_tank_chassis','modern_tank_destroyer_chassis'):return True
        if role in ('recon_vehicle','atgm_vehicle','command_vehicle') and target=='motorized_equipment':return True
        if role=='recon_vehicle' and target=='light_tank_chassis':return True
        if role=='light_tank' and target=='light_tank_amphibious_chassis':return True
        if role=='fighter_bomber' and target=='medium_plane_airframe':return True
        if role in ('truck','motorized_infantry'):return target in ('motorized_equipment','infantry_equipment')
        if role=='sp_howitzer':return target=='medium_tank_artillery_chassis'
        return False
    return bool(targets) and all(matches(t) for t in targets)


# Closed vocabulary for complete HOI4 fields. No vehicle, gun or aircraft
# designations are accepted. In particular an isolated "M4A1" has no role.
KEYS={
    'fighter':'fighter','jet_fighter':'fighter','light_jet_fighter':'fighter',
    'cas':'cas','jet_cas':'cas','jet_tac_bomber':'medium_bomber','jet_strat_bomber':'strategic_bomber',
    'helicopter_cas':'attack_helicopter','attack_helicopter':'attack_helicopter',
    'attack_helo_bat':'attack_helicopter','helicopter_fighter':'attack_helicopter',
    'helicopter_nav_bomber':'ship_helicopter','transport_helicopter':'utility_helicopter',
    'amphibious_armor':'amphibious_tank','iw_armor':'light_tank','medium_gw_armor':'medium_tank',
    'modern_light_tank':'light_tank','modern_mechanized_vehicle':'apc','bus_vehicle':'truck',
    'motorized_military_police':'truck','motorcycle':'motorcycle','motorbike':'motorcycle',
    'infantry':'infantry','militia':'infantry','paratrooper':'paratrooper','marine':'marine',
    'artillery':'field_gun','armored_car':'armored_car','heavy_mechanized_vehicle':'ifv',
    'ship_hull_super_carrier':'mega_carrier','ship_hull_ice_carrier':'ice_carrier',
    'ship_hull_cruiser_submarine':'cruiser_submarine','ship_hull_fleet_submarine':'fleet_submarine',
    'ship_hull_carrier':'fleet_carrier','ballistic_missile_equipment':'official_ballistic_missile_equipment',
    'md4_heavy_armor':'heavy_tank','md4_medium_armor':'mbt','md4_light_armor':'ifv',
    'md4_mechanized':'apc','md4_motorized':'light_tactical','md4_infantry':'infantry',
    'md4_motorized_vehicle':'light_tactical','generic_bicycle':'infantry',
}
TAIL=re.compile(r'_(?:entity|mesh|(?:alt|var)_\d+|snow|desert|winter|summer|camo|\d+)$',re.I)
PREFIX=re.compile(r'^(?:auth|new|hq|unified|sultanate|communism|communist|democratic|fascism|fascist|neutrality|constitutional_monarchy|commonwealth)_')
BRANCH=re.compile(r'^(?:apc|ifv|spaa|spg|mbt|airborne_ifv|wheeled_apc|wheeled_ifv)(?:_|$)')
TANK_VARIANT=re.compile(r'^(light|medium|heavy|modern)_(?:spaa|spg|td|amphibious_tank|flame_tank)$')


def structural_key(value,tags,aliases,roles,equipment):
    token=value or ''
    if '_gfx_' in token:token=token.split('_gfx_',1)[1]
    prefix,sep,rest=token.partition('_')
    if sep and prefix in tags and prefix not in ('CAS','APC','IFV','SAM','MD4','UAV','MRL'):
        token=rest
    token=token.lower().removeprefix('geo_')
    while (shorter:=PREFIX.sub('',TAIL.sub('',token)))!=token:token=shorter
    token=re.sub(r'^(as_fighter|mr_fighter|strike_fighter|fighter|cv_fighter)\d+$',r'\1',token)
    token=re.sub(r'^modern\d*_(armor|tank)\d*$',r'modern_\1',token)
    if re.fullmatch(r'fighter_\d+_(kamikaze|patrol|vs_bomber|vs_fighter)',token):token='fighter'
    if re.fullmatch(r'bomber_\d+_cas',token):token='cas'
    if re.fullmatch(r'transport_\d+_supplying',token):token='transport_plane'
    if token in ('guided_missile_equipment','nuclear_missile_equipment','sam_missile_equipment') and 'official_'+token in roles:
        return token,'official_'+token
    for key in (token,token.removesuffix('_equipment')):
        role=KEYS.get(key) or aliases.get(key) or equipment.get(key)
        if not role and (m:=BRANCH.match(key)):role=m[0].rstrip('_')
        if not role and key in roles and not key.startswith(('official_','utt_')):role=key
        if role in roles:return token,role
    # Only a delimited class field can qualify a following designation.
    # No matching against arbitrary substrings, e.g. Superfighter or M4A1.
    if (m:=re.fullmatch(r'(fighter|cv_fighter|cas|cv_cas|infantry|motorized|(?:light|medium|heavy|modern)_armor)_[a-z]+\d+[a-z0-9_-]*',token)):
        role=KEYS.get(m[1]) or aliases.get(m[1])
        if role in roles:return m[1],role
    return token,None


def hint(index,row,result,aliases,equipment):
    from pathlib import Path
    def parse(value):return structural_key(value,index.tags,aliases,index.roles,equipment)
    token,role=parse(row['entity'])
    if role:return 'source_key',token,role
    path=Path(result.get('mesh',''))
    for raw in (row.get('pdxmesh'),path.stem):
        key,role=parse(raw)
        if role:return 'mesh_key',key,role
    for folder in reversed(path.parent.parts):
        key=folder.lower()
        if key=='transport' and 'planes' in path.parts:return 'directory',key,'transport_aircraft'
        if key in ('gfx','units','models','planes','plane','tanks','ships','vehicles','infantry'):continue
        role=KEYS.get(key) or aliases.get(key) or (key if key in ('mbt','apc','ifv','truck','light_tank','medium_tank','heavy_tank') else None)
        if role in index.roles:return 'directory',key,role
    return '',token,None


def specializes(role,choices):
    match=TANK_VARIANT.fullmatch(role)
    if match and (match[1]+'_tank' if match[1]!='modern' else 'mbt') in choices:return True
    if role in ('apc','ifv') and choices<={'light_tank','mbt','apc'}:return True
    if role=='sp_howitzer' and choices=={'medium_spg'}:return True
    if role=='fighter' and 'official_medium_plane_fighter_airframe' in choices:return True
    if role=='naval_bomber' and choices=={'medium_bomber'}:return True
    if role in ('truck','cavalry') and choices=={'infantry'}:return True
    if role in ('marine','commando','paratrooper','mountain','motorized_infantry','mechanized_infantry'):
        return 'infantry' in choices
    if role in ('cas','fighter_bomber','naval_bomber','multirole','interceptor','recon_aircraft'):
        return 'fighter' in choices
    if role in ('carrier_cas','carrier_naval_bomber'):return 'carrier_fighter' in choices
    if role=='strategic_bomber':return 'heavy_bomber' in choices
    return False
