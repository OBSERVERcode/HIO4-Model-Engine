"""Reality suggestions are derived from source registrations, never model designations."""
from collections import defaultdict
import re
import source_keys

# Keys here are registered equipment archetypes, not fragments of asset filenames.
EQUIPMENT = {
    'light_tank_chassis':'light_tank','medium_tank_chassis':'medium_tank',
    'modern_tank_chassis':'mbt','super_heavy_tank_chassis':'superheavy_tank',
    'modern_tank_aa_chassis':'modern_spaa','modern_tank_artillery_chassis':'modern_spg',
    'modern_tank_destroyer_chassis':'modern_td','motorized_equipment':'truck',
    'mechanized_equipment':'apc','armored_car_equipment':'armored_car',
    'infantry_equipment':'infantry','fighter_equipment':'fighter','cv_fighter_equipment':'carrier_fighter',
    'jet_fighter_equipment':'fighter','CAS_equipment':'cas','cv_CAS_equipment':'carrier_cas',
    'nav_bomber_equipment':'naval_bomber','tac_bomber_equipment':'medium_bomber',
    'strat_bomber_equipment':'strategic_bomber','transport_plane_equipment':'transport_aircraft',
    'small_plane_airframe':'fighter','cv_small_plane_airframe':'carrier_fighter',
    'medium_plane_airframe':'medium_bomber','large_plane_airframe':'heavy_bomber',
}
# Legacy visual namespace paired with the required need in the mounted sub_unit.
MD = {
    'MD_medium_armor':('medium_tank_chassis','mbt'),
    'MD_light_armor':('medium_tank_flame_chassis','ifv'),
    'MD_mechanized':('medium_tank_amphibious_chassis','apc'),
    'MD_motorized':('util_vehicle_type','light_tactical'),
    'MD_infantry_2':('infantry_weapons_type','infantry'),
}


def registered_sprite(index, name):
    """Resolve cosmetic suffixes against the mounted dictionary, longest match first."""
    key=re.sub(r'_entity(?:_(?:desert|snow|winter|summer))?$','',name)
    if key==name:return
    keys=[key]
    prefix,sep,rest=key.partition('_')
    if sep and prefix in index.tags:keys.append(rest)
    if '_gfx_' in key:keys.append(key.split('_gfx_',1)[1])
    sprites=getattr(index.graph,'source_unit_sprites',{})
    for candidate in keys:
        token=candidate
        while token:
            actual='MD_'+token[4:] if token.startswith('MD4_') and token not in sprites else token
            if sprites.get(actual):
                entries=sprites[actual]
                if actual in MD:
                    need,role=MD[actual]
                    entry=next((e for e in entries if need in e['equipment_candidates']),None)
                    if entry:return actual,entry,role
                elif actual==token:return actual,entries[0],None
            shorter=re.sub(r'_(?:alt_\d+|var_\d+|snow|desert|winter|summer|\d+)$','',token)
            if shorter==token:break
            token=shorter


def resolve(index,row,result,conflicts,aliases):
    # Require an actual source sprite and matching unit need before using
    # a repurposed chassis. A custom entity name need not match the sprite.
    source_needs = {}
    for sprite, (need, mapped) in MD.items():
        if mapped not in index.roles:
            continue
        for entry in getattr(index.graph, 'source_unit_sprites', {}).get(sprite, ()):
            if need in entry.get('equipment_candidates', ()):
                source_needs[need] = (mapped, sprite, entry)
                break
    def role(key):
        key=key.lower()
        return aliases.get(key,key)
    def equipment(keys):
        found=set()
        for raw in keys:
            if not raw:continue
            key=re.sub(r'_\d+$','',raw)
            if key in source_needs:
                mapped, sprite, entry = source_needs[key]
                found.add(mapped)
                result.setdefault('source_needs', {})[key] = dict(role=mapped, sprite=sprite,
                    file=entry['file'], line=entry['line'], unit=entry['unit'])
                continue
            mapped=EQUIPMENT.get(key) or aliases.get(key.lower())
            if mapped:found.add(mapped)
            elif len(index.source_roles.get(key,()))==1:found.update(index.source_roles[key])
        return found & index.roles.keys()
    links=row['memberships']
    def kind(e):return e.get('kind','graphic_db.models')
    pools=equipment(e.get('equipment') for e in links if kind(e)=='graphic_db.models')
    direct=equipment(e.get('equipment') for e in links if kind(e).endswith('.model'))
    levels=equipment(e.get('archetype') or e.get('equipment') for e in links if kind(e)=='equipment.visual_level')
    sprites={role(e['sprite']) for e in links if e.get('sprite') and kind(e) in
             ('unit.sprite','equipment.sprite','equipment.visual_level')}
    sprites.intersection_update(index.roles)
    unit=registered_sprite(index,row['entity'])
    if unit:
        token,site,md=unit
        if md or not sprites and role(token) in index.roles:
            result['sprite_link']=dict(sprite=token,file=site['file'],line=site['line'],
                                       unit=site['unit'],need=site['equipment_candidates'])
            if 5 not in result['chains']:index.hits[5]+=1
            result['chains']=sorted(set(result['chains'])|{5})
            if md:sprites={md}
            else:sprites.add(role(token))
    sockets={str(a.get('node') or '').lower() for a in row.get('attachments',[])}
    soldier={'left_hand_node','right_hand_node'}<=sockets and any(
        a.get('slot') in ('rifle1','rifle2') for a in row['attachments'])
    pool_units={role(v) for e in links for v in (e.get('pool') or {}).get('sub_units',[])} & index.roles.keys()
    needs=equipment(k for e in links for k in e.get('equipment_candidates',[]))
    archetypes=equipment(e.get('archetype') or e.get('equipment') for e in links)
    # Structural fields are independent evidence. They do not invent a
    # game registration or change attribution of a shared foreign paint.
    key_by,key,hint=source_keys.hint(index,row,result,aliases,EQUIPMENT)
    if hint:
        result['source_key']=key
    if unit and unit[2]:
        hint=None  # Confirmed requirements of the mounted MD unit take priority.
    if not hint and key=='prototype_armor':
        bases={v for v in pools if v in ('light_tank','medium_tank','heavy_tank','mbt')}
        if len(bases)==1:hint=next(iter(bases));key_by='pool'
    if not hint and key in ('light_plane','jet_plane','modern_plane') and pools=={'fighter','carrier_fighter'}:
        # This is a single aircraft family shared by ordinary and carrier pools.
        hint='fighter'
        key_by='pool'
    for origin,choices in [('direct_equipment',direct),('visual_level',levels),
                           ('sprite',sprites),('pool',pools),('equipment',archetypes),
                           (key_by,{hint} if hint else set()),('sub_units',pool_units),('unit_need',needs)]:
        if not choices:continue
        if hint and origin!='direct_equipment' and (
                hint in choices and len(choices)>1 or source_keys.specializes(hint,choices)):
            choices={hint}
            origin=key_by
        if len(choices)>1:
            for support in (direct,levels,sprites,pools,pool_units):
                if len(choices & support)==1:
                    choices=choices & support
                    break
        if len(choices)>1:
            result['candidates']=conflicts['role']=sorted(choices)
            return
        selected=next(iter(choices))
        if soldier and selected not in ('infantry','marine','paratrooper','mountain','commando',
                                          'mechanized_infantry','motorized_infantry','militia'):
            conflicts['role']=sorted({selected,'infantry'})
            return
        if hint and hint!=selected and origin in ('pool','direct_equipment','visual_level') and not source_keys.specializes(selected,{hint}):
            conflicts['source_key']=sorted({hint,selected})
        result.update(role=selected,role_by=origin)
        return
    if soldier and 'infantry' in index.roles:
        result.update(role='infantry',role_by='attach_slots')


def propagate(rows):
    """One hop to a proven declaration only. Do not propagate speculative results."""
    sources={}
    meshes=defaultdict(set)
    for row in rows:
        c=row.get('classification',{})
        if c.get('role') and not c.get('conflicts'):
            sources[row['entity']]=c['role']
            if row.get('pdxmesh') and not row.get('attachments'):
                meshes[row['pdxmesh']].add(c['role'])
    for row in rows:
        c=row.get('classification')
        if not c or c.get('role') or c.get('conflicts') or row.get('auxiliary_refs'):continue
        parents=[d['entity'] for d in row.get('entity_chain',[])[1:] if d['entity'] in sources]
        roles={sources[k] for k in parents}
        same=meshes.get(row.get('pdxmesh'),set())
        if len(roles|same)>1:
            c['candidates']=sorted(roles|same)
        elif roles:
            c.update(role=sources[parents[0]],role_by='registered_clone',linked_entity=parents[0])
        elif same:
            # Sharing geometry alone does not establish an equipment registration.
            c['linked_mesh']=row['pdxmesh']
            c['candidates']=sorted(same)
