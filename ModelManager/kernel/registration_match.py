"""Conservative second pass for grouped registrations, scoped to one host."""
import re
from collections import defaultdict


def tank_bridge(eq, tech):
    """The pre-designer equipment and the NSB chassis share a generation, not a suffix."""
    if eq=='gw_tank_equipment' and tech==['gwtank']:
        return 'light_tank_chassis','gwtank_chassis'
    m=re.fullmatch(r'(light|medium|heavy|modern|super_heavy)_tank(_artillery|_destroyer|_aa)?_equipment_([123])',eq)
    if not m:return
    weight,variant,number=m.groups()
    part={None:'tank','_artillery':'art','_destroyer':'td','_aa':'spaa'}[variant]
    if weight in ('modern','super_heavy'):
        if number!='1':return
        generation='main_battle' if weight=='modern' else weight
        expected=generation+'_tank' if not variant else weight+'_'+part
    else:
        generation=['basic','improved','advanced'][int(number)-1]+'_'+weight
        expected=generation+'_'+part
    if tech==[expected]:
        return weight+'_tank'+(variant or '')+'_chassis',generation+'_tank_chassis'


def reconcile(model,group,tiers,allowed,extra,targets,scoped,pending):
    rows={r['entity']:r for r in (model['source_inventory'],*model['source_inventory'].get('aliases',()))
          if r.get('entity')}
    decisions=[]
    unmatched=set()
    pools=defaultdict(set)
    for s in group['sites']:
        if s.get('kind')=='graphic_db.models':
            pools[s['tag']].add(s['equipment'])
    for i in pending:
        s=group['sites'][i]
        eq,tag,tech=s['equipment'],s['tag'],s['technologies']
        pool=s.get('kind')=='graphic_db.models'
        visual=s.get('kind')=='equipment.visual_level'
        role=pin=''
        reason='unmatched'
        if not eq:
            # Only the complete structural equipment key of this country's own
            # entity is authoritative. A bare sprite number is not a tier.
            key=s.get('sprite','')
            if s.get('kind')!='source_key' or s.get('entity')!=tag+'_'+key+'_entity':continue
            choices=[(r,p) for r,t,p in tiers.get(key,()) if r in allowed and key.startswith(r+'_')]
            if len(choices)!=1:continue
            role,pin=choices[0]
            reason='source_key'
        elif pool:
            family=tiers.aliases.get(eq,eq)
            if family in tiers.families and (family in allowed or family in extra):
                role=family
                reason='family'
                # A family without a tier is evidence for the editor only.
                # Preserve the independent scope from sprites and exact pins.
            elif tiers.host=='utt' and 'modern_tank_artillery_chassis' in allowed and re.fullmatch(
                    r'medium_tank_artillery_chassis_[0-9]+',eq) and len(tech)==1 and re.fullmatch(r'mbt_tech(_[0-9]+)?',tech[0]):
                years={int(x['year']) for x in rows.get(s.get('entity'),{}).get('memberships',())
                       if x.get('kind')=='technology.enable_equipments' and x.get('equipment')==eq
                       and x.get('technology') in tech and str(x.get('year','')).isdigit()}
                if len(years)==1:
                    role='modern_tank_artillery_chassis'
                    year=years.pop()
                    floor=max((y for y in tiers.dated[role] if y<=year),default=None)
                    pins=tiers.dated[role].get(floor,())
                    if len(pins)==1:
                        pin=next(iter(pins))
                        reason='source_year'
            elif (not tiers.get(eq) and tiers.host=='utt' and re.fullmatch(
                    r'(amphibious_tank_chassis_[2-5]|super_heavy_tank(_artillery|_destroyer|_aa)?_chassis_2|medium_tank_rocket_chassis_[0-4])',eq)):
                # A source-only pool (including unused designer slots) is not
                # permission to substitute a different weapon or technology.
                reason='source_only'
        elif visual and tiers.host in ('utt','vanilla'):
            bridge=tank_bridge(eq,tech)
            # Vanilla and UTT give the same first MBT unlock a different
            # numeric suffix. Require both the current role and the exact tech.
            if (tiers.host=='utt' and eq=='modern_tank_chassis_1' and tech==['main_battle_tank_chassis']
                    and 'modern_tank_chassis' in allowed):
                bridge=('modern_tank_chassis',tech[0])
            if bridge:
                family,unlock=bridge
                pins=tiers.by_tech.get((family,unlock),())
                # Derived weapons need independent confirmation from the
                # designer pool or this model's actual target roles.
                if len(pins)==1 and (family in allowed or family in extra and
                        (family in targets.get(tag,{}) or family in pools[tag])):
                    role,pin=family,next(iter(pins))
                    reason='chassis'
                elif allowed and extra:
                    reason='level_only'
            elif allowed and extra and not any(r in allowed for r,t,p in tiers.get(eq,())):
                if (eq in tiers or eq in ('gw_armored_car_equipment','armored_car_at_equipment')):
                    reason='level_only'
        if reason=='unmatched':unmatched.add((tag,eq))
        if pin:targets[tag][role].add(pin)
        decisions.append(dict(site=i,reason=reason,role=role,pin=pin))
    # MD4 utility vehicles use util_vehicle_4 (1995). The sprite must also
    # require that archetype. Never infer this generation from a mesh name.
    c=model['source_inventory'].get('classification',{})
    sprite=c.get('sprite_link') or {}
    if (tiers.host=='utt' and group['role']=='light_tactical' and 'motorized_equipment' in allowed
            and c.get('source_key')=='md4_motorized' and sprite.get('sprite')=='MD_motorized'
            and 'util_vehicle_type' in sprite.get('need',()) and not any(s['equipment'] for s in group['sites'])):
        dates=tiers.dated['motorized_equipment']
        pins=dates.get(max((y for y in dates if y<=1995),default=None),())
        if len(pins)==1:
            for tag in {group['country'],*group['users']}:
                targets[tag]['motorized_equipment'].update(pins)
    return decisions,unmatched


def grouped_fallback(model,tag,role,tiers,year,mode):
    """Only repair uncovered requests. Never change a valid or manually pinned slot."""
    from registration_groups import active_group
    from hio4_tier_plan import identity
    group=active_group(model)
    if not group or mode not in ('early','ambiguous'):return
    inv=model['source_inventory']
    if mode=='early' and tag==group['country'] and role in ('mechanized_equipment','armored_car_equipment'):
        # Source owner absent from the donor's registrations. Only use the
        # sole evidenced tier of the same appearance, never copy a country's settings.
        targets=model['registration_links']['utt']['targets']
        pins={pin for choices in targets.values() for pin in choices.get(role,())}
        if len(pins)==1 and tag not in targets:
            return next((t for t in tiers if identity(t) in pins),None)
    if role=='motorized_equipment' and group['role']=='truck':
        sprites=[e for row in (inv,*inv.get('aliases',())) for e in row.get('memberships',())
                 if e.get('kind')=='unit.sprite' and e.get('sprite')=='motorized'
                 and 'motorized_equipment' in e.get('equipment_candidates',())]
        if not sprites or not isinstance(year,int):return
        tech='tech_trucks' if year<1936 else 'motorised_infantry'
        if year<1936 and not any(s['entity'].endswith('_motorized_0_entity') for s in group['sites']):return
        if year>=1950:return
        matches=[t for t in tiers if t['technology']==tech and t['year']==1936]
        if len(matches)==1:return matches[0]
