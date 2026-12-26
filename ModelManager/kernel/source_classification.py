"""Deterministic import evidence. Registration scope, physical owner and role are separate."""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from audit_entries import TYPES
import import_roles
from hio4_source_scan import scalar, walk, parse
from hio4_source_graph import file_stamp
from hio4_asset_resources import mesh_images, overridden_images
from source_layers import project_files

NATIONS=dict(zip(
    'china chinese czechoslovak czech danish finnish french france germany german italian italy japanese japan dutch norwegian polish soviet russian swedish british britisharmy american yugoslav australian canadian ukrainian turkish spanish'.split(),
    'PRC PRC CZE CZE DEN FIN FRA FRA GER GER ITA ITA JAP JAP HOL NOR POL SOV SOV SWE ENG ENG USA YUG AST CAN UKR TUR SPR'.split()))
ROLES={
    'cvfighter':'carrier_fighter','cv_fighter':'carrier_fighter','cvcas':'carrier_cas','cv_cas':'carrier_cas',
    'cv_nav_bomber':'carrier_naval_bomber','cvnav':'carrier_naval_bomber','nav_bomber':'naval_bomber',
    'nav':'naval_bomber','tacbomber':'medium_bomber','tac_bomber':'medium_bomber',
    'strat_bomber':'strategic_bomber','stratbomber':'strategic_bomber','transport_plane':'transport_aircraft',
    'maritime_patrol_plane':'patrol_aircraft','scout_plane':'recon_aircraft','heavy_fighter':'fighter',
    'small_plane_cas_airframe':'cas','small_plane_naval_bomber_airframe':'naval_bomber',
    'cv_small_plane_airframe':'carrier_fighter','cv_small_plane_cas_airframe':'carrier_cas',
    'cv_small_plane_naval_bomber_airframe':'carrier_naval_bomber','small_plane_airframe':'fighter',
    'modern_armor':'mbt','modern_tank':'mbt','super_heavy_armor':'superheavy_tank',
    'infantry_fighting_vehicle':'ifv','heavy_mechanized':'ifv','mechanized':'apc','mechanized_vehicle':'apc',
    'motorized':'truck','motorized_vehicle':'truck','special_forces':'commando','militia_bat':'infantry',
    'l_marine_bat':'marine','mech_marine_bat':'marine','infantry_weapon_mg':'machine_gun',
    'infantry_weapon_rifle':'rifle','sp_arty_bat':'sp_howitzer','marine_bat':'marine',
    'paratroopers':'paratrooper','mountaineers':'mountain','carrier':'fleet_carrier',
    'helicopter_brigade':'utility_helicopter','attack_helicopter_brigade':'attack_helicopter',
    'strike_fighter':'fighter_bomber','as_fighter':'fighter','mr_fighter':'multirole',
    'sp_aa_bat':'sp_aa','l_arm_bat':'light_tank','mot_marine_bat':'marine','mot_militia_bat':'motorized_infantry',
    'mot_air_inf_bat':'motorized_infantry','mech_air_inf_bat':'mechanized_infantry',
    'bicycle':'infantry','vehicle_infantry_rifle':'infantry'}
for size in ('light','medium','heavy','modern'):
    for kind,end in [('armor','tank'),('tank_artillery','spg'),('sp_artillery_brigade','spg'),
                     ('tank_destroyer_brigade','td'),('tank_destroyer','td'),
                     ('sp_anti_air_brigade','spaa'),('tank_aa','spaa')]:
        ROLES.setdefault(size+'_'+kind,size+'_'+end)
NUMBER=re.compile(r'(?:^|_)([TASVIH])([1-9]\d{3,})(?=_|$)')
COUNTRY=re.compile(r'^[A-Z][A-Z0-9]{2}$')


def register_tags(state,tags):
    """Allocate only for used source countries. Existing ranges and identities always win."""
    from hio4_core import new_uid
    rows=state['countries']
    start=max((c['range_end'] for c in rows),default=999)+1
    for tag in sorted(set(tags)-{c['source_tag'] for c in rows}):
        if COUNTRY.fullmatch(tag) and not re.fullmatch(r'D\d\d',tag):
            rows.append(dict(country_uid=new_uid(),source_tag=tag,game_tag=tag,range_start=start,range_end=start+999))
            start+=1000


def tag_definitions(graph):
    if hasattr(graph,'source_tags'):return graph.source_tags
    tags=set(json.loads((Path(__file__).resolve().parents[1]/'src/countryNames.json').read_text('utf8')))
    definitions={}
    for layer,rel,path in project_files(graph.roots,('common/country_tags',),'.txt',issues=graph.errors):
        try:
            for n in parse(path.read_text('utf-8-sig')):
                if COUNTRY.fullmatch(n['key'] or '') and isinstance(n['value'],str):
                    tags.add(n['key'])
                    definitions[n['key']]='common/'+n['value'].replace('\\','/').casefold()
        except (ValueError,OSError,RecursionError) as exc:
            graph.errors.append(dict(file=rel,layer=layer,error=str(exc)))
    graph.source_tags=(tags,definitions)
    return tags,definitions


def scope_index(graph):
    tags,definitions=tag_definitions(graph)
    cultures=defaultdict(set)
    for tag,path in definitions.items():
        if culture:=getattr(graph,'source_cultures',{}).get(path,{}).get('graphical_culture'):
            cultures[culture].add(tag)
    return {t for t in tags if not re.fullmatch(r'D\d\d',t)},cultures


def auxiliary(graph):
    refs=defaultdict(list)
    for layer,rel,path in project_files(graph.roots,('gfx/train_gfx_database','map'),'.txt',issues=graph.errors):
        if rel.startswith('map/') and rel.casefold()!='map/ambient_object.txt':continue
        key='type' if rel.startswith('map/') else 'entity'
        try:
            for n in walk(parse(path.read_text('utf-8-sig'))):
                if n['key']==key and isinstance(n['value'],str):
                    refs[n['value']].append(dict(chain=16 if key=='type' else 15,file=rel,line=n['line'],layer=layer))
        except (ValueError,OSError,RecursionError) as exc:
            graph.errors.append(dict(file=rel,layer=layer,error=str(exc)))
    return refs


def surface(graph,mesh):
    """Only the active mesh's colour channels, excluding passenger weapons and normal maps."""
    if not mesh:return '',[]
    try:
        view=graph.effective_view('pdxmesh',mesh)
        nodes=view['nodes']
        raw=scalar(nodes,'file')
        if not raw:return '',[]
        info=graph.file(raw,view['relative'])
        settings=[n['value'] for n in nodes if (n['key'] or '').lower()=='meshsettings' and isinstance(n['value'],list)]
        images,slots=mesh_images(*file_stamp(info['path']))
        skip=overridden_images(slots,settings)
        colors=[raw for slot,ch,raw in images if (slot,ch) not in skip and ch=='texture_diffuse']
        colors.extend(n['value'] for s in settings for n in s if (n['key'] or '').lower() in
                      ('texture_diffuse','texturefile') and isinstance(n['value'],str))
        return info['relative'],sorted(set(colors))
    except (ValueError,OSError,KeyError,RecursionError):
        return '',[]


class Classifier:
    def __init__(self,graph,project,countries):
        from hio4_host_profiles import GAME_LINKS,roles_by_id
        self.graph=graph
        self.roles=roles_by_id(project)
        self.tags,self.cultures=scope_index(graph)
        self.ranges={c['range_start']//1000:c['source_tag'] for c in countries}
        self.tags.update(self.ranges.values())
        self.tags.discard('GEN')
        self.source_roles=defaultdict(set)
        for key,role in self.roles.items():
            # Do not turn approximate recommendations into scan evidence.
            entry=GAME_LINKS.get(key,{})
            source=entry.get('official_key') if 'legacy' in entry else role.get('official_key')
            if source:self.source_roles[source].add(key)
        self.refs=auxiliary(graph)
        self.meshes={}
        self.hits=Counter()

    def countries(self,value):
        found=set()
        for part in re.split(r'[^a-zA-Z0-9]+',value):
            token=re.sub(r'(?<=^[A-Z]{3})\d{4}$','',part)
            # Lowercase geo is a namespace. Uppercase GEO is also a playable country.
            if token in self.tags and token not in ('MODERN','USMC'):found.add(token)
            elif token.lower() in NATIONS:found.add(NATIONS[token.lower()])
            elif token.lower() in ('usa','ger','sov','jap','eng','fra','ita','prc','ukr','aus','pol','cze','chi'):
                found.add(token.upper())
        return found & self.tags

    def classify(self,row):
        links=row['memberships']
        name=row['entity']
        mesh=row.get('pdxmesh') or ''
        chains=set()
        if row.get('source'):chains.add(3)
        if row.get('attachments') or any(f['relative'].lower().endswith('.anim') for f in row['physical_files']):chains.add(4)
        # Resolve a vehicle via its actual frame sockets, never via its model name.
        frame=any(a.get('node')=='vehicle' for a in row.get('attachments',[]))
        if frame:
            targets=set()
            for a in row.get('attachments',[]):
                if a.get('kind')!='attach' or a.get('node')!='vehicle':continue
                try:
                    target=scalar(self.graph.effective_view('entity',a['target'])['nodes'],'pdxmesh')
                    if target:targets.add(target)
                except (ValueError,KeyError):pass
            if len(targets)==1:mesh=next(iter(targets))
        if mesh not in self.meshes:self.meshes[mesh]=surface(self.graph,mesh)
        path,colors=self.meshes[mesh]
        if path:chains.add(1)
        if colors:chains.add(2)
        refs=self.refs.get(name,[])
        if refs:
            row['auxiliary_refs']=refs
            chains.update(r['chain'] for r in refs)
        uses=set()
        pools=set()
        sprites=set()
        equipment=set()
        scopes=set()
        for e in links:
            kind=e.get('kind','graphic_db.models')
            if kind=='unit.sprite':chains.add(5)
            elif kind.startswith('equipment'):chains.add(6)
            elif kind in ('set_technology','technology.enable_equipments'):chains.add(9)
            elif kind=='graphic_db.models':chains.add(10)
            elif kind.endswith('.optional_assets'):chains.add(12)
            elif kind.endswith('.model'):chains.add(11)
            elif kind=='override_model':chains.add(13)
            if e.get('source_name') and (hits:=getattr(self.graph,'design_uses',{}).get((e.get('country'),e.get('equipment'),e['source_name']))):
                chains.add(14)
                row.setdefault('design_references',[]).extend(hits)
            if any(e.get(k) for k in ('parent','family','alias','archetype','duplicate_of')):chains.add(8)
            scope=e.get('country')
            if scope and scope in self.tags:uses.add(scope)
            elif scope:scopes.add(scope)
            if e.get('sprite'):sprites.add(e['sprite'])
            pools.update((e.get('pool') or {}).get('sub_units',[]))
            equipment.update(e.get('equipment_candidates') or [])
            equipment.update(e[k] for k in ('equipment','archetype','parent','family','alias') if e.get(k))
        for link in row.get('source_relinks',[]):
            if link.get('kind')=='graphic_db.models':
                chains.add(10)
                if link.get('country') in self.tags:uses.add(link['country'])
        prefix=name.split('_')[0]
        if prefix in self.tags and not uses and not scopes:uses.add(prefix)
        for culture,tags in self.cultures.items():
            if name.startswith(culture+'_'):
                row.setdefault('culture_users',{})[culture]=sorted(tags)
                scopes.add(culture)
                chains.add(7)
        numbers=[(major,self.ranges[int(n)//1000]) for key in (name,mesh,*sprites)
                 for major,n in NUMBER.findall(key) if len(n)<=9 and int(n)//1000 in self.ranges]
        if uses or numbers:chains.add(7)
        result=dict(chains=sorted(chains),users=sorted(uses),scopes=sorted(scopes))
        # A 2D sprite can corroborate a national branch. Never require the image or
        # promote its prefix to physical owner, even for a sole icon in a pool.
        sprite_tags={m[1] for e in links if (m:=re.match(r'^GFX_([A-Z0-9]{3})_',e.get('icon') or ''))
                     and m[1] in self.tags}
        if sprite_tags:result['icon_scopes']=sorted(sprite_tags)
        self.hits.update(chains)
        conflicts={}
        def decide(field,levels):
            for origin,candidates in levels:
                candidates=set(filter(None,candidates))
                if len(candidates)>1:
                    conflicts[field]=sorted(candidates)
                    return
                if candidates:
                    result[field]=next(iter(candidates))
                    result[field+'_by']=origin
                    return
        livery=set()
        body=set()
        for color in colors:
            if re.search(r'(^|[_/])(tracks?|threads?|treads?|wheels?|gun|rifle|weapons?)([_./]|$)',color,re.I):continue
            paint=self.countries(color)
            livery.update(paint)
            if Path(color).stem.casefold()==Path(path).stem.casefold():body.update(paint)
        directory=Path(path).parent.as_posix()
        asset=(row.get('source') or {}).get('file','')
        file_tags=self.countries(Path(path).stem)
        mesh_tags=self.countries(mesh)
        physical=file_tags or mesh_tags
        if len(livery)>1 and len(mesh_tags)==1 and mesh_tags<=livery:
            # A named unit may override just the uniform while keeping generic
            # or inherited equipment textures. Require a matching colour override.
            overrides=set()
            for setting in self.graph.effective_view('pdxmesh',mesh)['nodes']:
                if (setting['key'] or '').lower()!='meshsettings' or not isinstance(setting['value'],list):continue
                for slot in setting['value']:
                    if (slot['key'] or '').lower()=='texture_diffuse' and slot['value'] in colors:
                        overrides.update(self.countries(slot['value']))
            if overrides==mesh_tags and file_tags and livery==file_tags|overrides and file_tags!=overrides:
                body=overrides
        # A national crew in a generic vehicle establishes the assembled variant,
        # not the ownership of the underlying generic truck or a foreign livery.
        crew=set()
        if frame and prefix in self.tags and not livery and not physical and 'generic_motorized' in path.lower():
            for a in row.get('attachments',[]):
                if a.get('kind')!='attach' or a.get('node')!='infantry':continue
                try:
                    passenger=scalar(self.graph.effective_view('entity',a['target'])['nodes'],'pdxmesh')
                    if passenger not in self.meshes:self.meshes[passenger]=surface(self.graph,passenger)
                    cabin,uniform=self.meshes[passenger]
                    crew.update(self.countries(' '.join(uniform)) or self.countries(cabin))
                except (ValueError,KeyError):pass
        if crew!={prefix}:crew.clear()
        # A recipient prefix or icon alone never establishes physical ownership.
        decide('country',[('diffuse',body or livery),('mesh',physical),('directory',self.countries(directory)),
                          ('number',{tag for _,tag in numbers}),('crew',crew),('asset',self.countries(asset))])
        if numbers:result['numbers']=sorted({major+'_'+tag for major,tag in numbers})
        if livery:result['paint']=[c for c in colors if self.countries(c)&(body or livery)][:3]
        if path:result['mesh']=path
        if not refs or links:
            import_roles.resolve(self,row,result,conflicts,ROLES)
        if numbers and result.get('role') and self.roles[result['role']]['major'] not in {m for m,_ in numbers}:
            conflicts['major']=sorted({m for m,_ in numbers}|{self.roles[result['role']]['major']})
        if conflicts:result['conflicts']=conflicts
        if prefix in self.tags and prefix not in ('GEN','APC','IFV','CAS','SAM','UAV','MD4'):
            result['entity_tag']=prefix
            if not result.get('country') and not result.get('role') and not scopes and uses<={prefix}:
                result.update(country=prefix,country_by='entity_tag')

        row['classification']=result

    def report(self):
        return dict(chains=[dict(id=i,name=name,models=self.hits[i]) for i,name in enumerate(TYPES,1)],
            references=getattr(self.graph,'reference_counts',{}),
            auxiliary=sum(map(len,self.refs.values())),cultures=len(self.cultures))
