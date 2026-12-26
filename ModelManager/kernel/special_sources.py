"""Static project outputs joined to real model entries. No script evaluation or export rules."""
from collections import defaultdict
import re
from hio4_source_scan import fields, scalar
from hio4_source_icons import model_icon_candidate
from variant_sources import contexts
from original_routes import pool_record, translated
from local_review import label_disputes

OUTPUTS={'enable_equipments','enable_subunits','enable_equipment_modules','set_technology'}
IGNORE={'limit','trigger','available','allowed','allow','effect_tooltip','custom_effect_tooltip'}


def blocks(nodes,key):
    return (v for v in fields(nodes,key) if isinstance(v,list))


def values(nodes,key):
    return [a['value'] for b in blocks(nodes,key) for a in b
            if not a['key'] and isinstance(a['value'],str)]


def outputs(nodes):
    for node,trail in contexts(nodes,OUTPUTS):
        data=node['value']
        if not isinstance(data,list) or any(t['key'].lower() in IGNORE for t in trail):continue
        kind=node['key'].lower()
        guards=[a['code'] for a in data if a['key']=='limit']
        for atom in data:
            if kind=='set_technology':
                if atom['value'] not in ('1','yes'):continue
                key=atom['key']
            else:
                if atom['key']:continue
                key=atom['value']
            if key and isinstance(key,str):
                yield dict(kind=kind,key=key,line=atom['line'],path=trail,limits=guards)


def unique(rows):
    return rows[0] if len(rows)==1 else {}


def location(row):
    return {k:row[k] for k in ('file','line','layer') if k in row}


class SpecialSources:
    def __init__(self,rank):
        self.rank=rank
        self.projects={}
        self.effects=set()
        self.calls=defaultdict(list)
        self.techs={}
        self.units=defaultdict(list)
        self.raids=defaultdict(list)
        self.icons=defaultdict(list)
        self.models=defaultdict(set)
        self.by_equipment=defaultdict(list)
        self.by_unit=defaultdict(list)
        self.by_module=defaultdict(list)

    def pool(self,scope,equipment,info):
        for node in equipment['value']:
            if node['key']!='pool' or not isinstance(node['value'],list):continue
            pool=pool_record(node)
            pair=scope,equipment['key']
            self.models[pair].update(pool.get('models',()))
            if not pool.get('icons') or pool.get('models'):continue
            if any(k in pool for k in ('unsupported','sequence','limit','sub_units','cultures','ideologies')):continue
            for token in pool['icons']:
                self.icons[pair].append(dict(icon=token,file=info['relative'],layer=info['layer'],line=node['line']))

    def effect_calls(self,groups):
        for group in groups:
            for call,trail in contexts(group,self.effects):
                if call['value']=='yes' and not any(t['key'].lower() in IGNORE for t in trail):
                    yield dict(effect=call['key'],line=call['line'],path=trail)

    def script(self,nodes,rel,layer):
        def site(n):return dict(file=rel,line=n['line'],layer=layer)
        if rel.lower().startswith('common/special_projects/projects/'):
            for n in nodes:
                data=n['value']
                if not n['key'] or not isinstance(data,list):continue
                groups=list(blocks(data,'project_output'))
                if not groups:continue
                record=dict(site(n),project=n['key'],conditions=[a['code'] for a in data
                    if a['key'] in ('allowed','available','visible')],outputs=[o for g in groups for o in outputs(g)])
                record['calls']=list(self.effect_calls(groups))
                self.projects[n['key']]=record
        elif rel.lower().startswith('common/raids/'):
            for group in blocks(nodes,'types'):
                for raid in group:
                    data=raid['value']
                    if not isinstance(data,list):continue
                    needs=[k for req in blocks(data,'unit_requirements') for eq in blocks(req,'equipment')
                           for k in values(eq,'type')]
                    if len(set(needs))!=1:continue
                    for model in blocks(data,'unit_model'):
                        if entity:=scalar(model,'entity'):
                            self.raids[entity].append(dict(site(raid),raid=raid['key'],equipment=needs[0]))
        for group in blocks(nodes,'technologies'):
            for tech in group:
                body=tech['value']
                if not tech['key'] or not isinstance(body,list):continue
                projects=set()
                if scalar(body,'is_special_project_tech')=='yes':
                    for cond in blocks(body,'allow'):
                        for a,trail in contexts(cond,{'is_special_project_completed'}):
                            if isinstance(a['value'],str) and not any(t['key'].lower()=='not' for t in trail):
                                projects.add(a['value'].removeprefix('sp:'))
                self.techs[tech['key']]=dict(site(tech),projects=sorted(projects),outputs=list(outputs(body)),
                    calls=list(self.effect_calls(blocks(body,'on_research_complete'))),
                    allow=[a['code'] for a in body if a['key']=='allow'])
        for group in blocks(nodes,'sub_units'):
            for n in group:
                body=n['value']
                if not n['key'] or not isinstance(body,list):continue
                needs=[a['key'] for b in blocks(body,'need') for a in b if a['key'] and a['value'] not in ('0','0.0')]
                self.units[n['key']].append(dict(site(n),unit=n['key'],sprite=scalar(body,'sprite'),
                    group=scalar(body,'group'),needs=needs))

    def index(self,definitions):
        self.definitions=definitions
        self.types={k:unique(rows).get('types') for k,rows in definitions.items()}
        self.sprites=defaultdict(set)
        self.users=defaultdict(list)
        for key,rows in self.units.items():
            u=unique(rows)
            if not u.get('sprite'):continue
            self.sprites[u['sprite']].add(key)
            for need in u['needs']:self.users[need].append(u)
        self.family=defaultdict(set)
        for key,rows in definitions.items():
            if arch:=unique(rows).get('archetype'):self.family[arch].add(key)
        def register(p,o,**extra):
            index={'enable_equipments':self.by_equipment,'enable_subunits':self.by_unit,
                   'enable_equipment_modules':self.by_module}.get(o['kind'])
            if index is None:return
            row=dict(project=p['project'],conditions=p['conditions'],output=o,**location(p),**extra)
            if row not in index[o['key']]:index[o['key']].append(row)
        def tech_calls(p,tech,t,**extra):
            for call in t['calls']:
                row=dict(location(p),project=p['project'],conditions=p['conditions'],call=call,
                         viaTech=tech,tech_site=location(t),**extra)
                self.calls[call['effect']].append(row)
        for p in self.projects.values():
            for call in p['calls']:
                self.calls[call['effect']].append(dict(location(p),project=p['project'],conditions=p['conditions'],call=call))
            for o in p['outputs']:
                register(p,o)
                if o['kind']=='set_technology' and (t:=self.techs.get(o['key'])):
                    tech_calls(p,o['key'],t,grant=o)
                    for result in t['outputs']:
                        register(p,result,viaTech=o['key'],tech_site=location(t),grant=o)
        for tech,t in self.techs.items():
            for project in t['projects']:
                if p:=self.projects.get(project):
                    tech_calls(p,tech,t,allow=t['allow'])
                    for o in t['outputs']:register(p,o,viaTech=tech,tech_site=location(t),allow=t['allow'])
        self.by_type=defaultdict(list)
        for key in self.by_equipment:
            self.by_type[key].append(key)
            if arch:=unique(definitions.get(key,[])).get('archetype'):self.by_type[arch].append(key)

        self.by_sprite=defaultdict(set)
        for eq in self.by_equipment:
            d=unique(definitions.get(eq,[]))
            arch=d.get('archetype') or eq
            family=unique(definitions.get(arch,[]))
            if sprite:=d.get('sprite') or family.get('sprite'):self.by_sprite[sprite].add(eq)
            for key in {arch,eq}:
                for u in self.users.get(key,()):self.by_sprite[u['sprite']].add(eq)

    def records(self,item):
        entity=item['entity']
        rows=[]
        def add(origin,eq,link,**extra):
            definition=unique(self.definitions.get(eq,[]))
            arch=definition.get('archetype') or eq
            family=unique(self.definitions.get(arch,[]))
            r=dict(origin,equipment=eq,archetype=arch,link=link,**extra)
            if definition:r['definition']=location(definition)
            if family:r['family_site']=location(family)
            if types:=self.types.get(eq) or self.types.get(arch):r['types']=types
            for field in ('parent','year','visual_level'):
                if value:=definition.get(field) or family.get(field):r[field]=value
            if r not in rows:rows.append(r)
        links=item['memberships']
        for e in links:
            if e.get('kind') in ('equipment','technology.enable_equipments','set_technology'):continue
            ctx=e.get('context',{})
            path=ctx.get('path',[])
            if ctx.get('tooltip') or e.get('recovered') or any(
                part['key'].lower() in IGNORE for part in path):continue
            kind=e.get('kind','graphic_db.models')
            if kind.startswith(('create_','set_')) and e.get('variant_line'):
                origins=[]
                if len(path)>1 and path[1]['key']=='project_output':
                    p=self.projects.get(path[0]['key'])
                    if p and p['file']==e['file'] and p['layer']==e['layer']:
                        origins.append(dict(location(p),project=p['project'],conditions=p['conditions']))
                if ctx.get('effect'):origins.extend(self.calls.get(ctx['effect'],()))
                for part in path:
                    for gate in part.get('projects',[]):
                        if p:=self.projects.get(gate['project']):
                            origins.append(dict(location(p),project=p['project'],conditions=p['conditions'],gate=gate))
                # Using an unlocked module does not mean the project created the model.
                for module in e.get('modules',[]):
                    for o in self.by_module.get(module,()):
                        note=dict(o,module=module,site=location(e))
                        if note not in item.setdefault('special_modules',[]):item['special_modules'].append(note)
                for origin in origins:
                    add(origin,e.get('equipment'),kind,scope=e.get('country'),icon=e.get('icon'),
                        preset=e.get('source_name'),context=ctx,modules=e.get('modules',[]),site=location(e))
                continue
            if not (key:=e.get('equipment')):continue
            for eq in self.by_type.get(key,()):
                # A whole archetype with several children does not identify a particular unlock.
                if key!=eq and len(self.family[key])!=1:continue
                pool=e.get('pool',{})
                filtered=any(k in pool for k in ('unsupported','sequence','limit','cultures','sub_units','ideologies'))
                for o in self.by_equipment[eq]:
                    add(o,eq,kind,scope=e.get('country'),site=location(e),icon=e.get('icon'),filtered=filtered)
        for raid in self.raids.get(entity,()):
            for eq in self.by_type.get(raid['equipment'],()):
                if eq!=raid['equipment'] and len(self.family[raid['equipment']])!=1:continue
                for o in self.by_equipment[eq]:add(o,eq,'raid.unit_model',raid=raid['raid'],site=location(raid))
        # An exact sprite can itself contain a numeric suffix. Do not strip it as a level.
        sprites={entity.removesuffix('_entity')} if entity.endswith('_entity') else set()
        sprites.update(e['sprite'] for e in links if e.get('sprite') and e['kind'] in ('unit.sprite','equipment.sprite'))
        for sprite in sorted(sprites):
            for unit in sorted(self.sprites.get(sprite,())):
                u=unique(self.units[unit])
                for o in self.by_unit.get(unit,()):
                    if len(self.sprites[sprite])>1 and not all(
                        any(v['project']==o['project'] for v in self.by_unit.get(k,())) for k in self.sprites[sprite]):continue
                    concrete=[eq for key in u['needs'] for eq in self.by_type.get(key,())
                              if any(v['project']==o['project'] for v in self.by_equipment[eq])]
                    if not concrete and unit!=sprite and len(self.sprites[sprite])==1:continue
                    eq=unique(concrete) or None
                    add(o,eq,'unit.sprite',unit=unit,sprite=sprite,needs=u['needs'],site=location(u))
        candidates=set()
        for sprite in sprites:candidates.update(self.by_sprite.get(sprite,()))
        for eq in sorted(candidates):
            outputs_=self.by_equipment[eq]
            d=unique(self.definitions.get(eq,[]))
            arch=d.get('archetype') or eq
            family=unique(self.definitions.get(arch,[]))
            sprite=d.get('sprite') or family.get('sprite')
            if not d or len(self.family[arch])>1:continue
            if d.get('visual_level') and not any(e.get('equipment')==eq for e in links):continue
            for o in outputs_:
                if sprite and sprite in sprites:
                    add(o,eq,'equipment.sprite',sprite=sprite)
                for u in self.users.get(arch,[])+self.users.get(eq,[]):
                    if u['sprite'] not in sprites:continue
                    if len(self.sprites[u['sprite']])>1 and not all(
                        arch in unique(self.units[k])['needs'] or eq in unique(self.units[k])['needs']
                        for k in self.sprites[u['sprite']]):continue
                    add(o,eq,'unit.need',unit=u['unit'],sprite=u['sprite'],site=location(u))
        return rows


    def enrich(self,item,names,lookup):
        rows=self.records(item)
        if not rows:return
        from special_scope import project_tags
        for row in rows:
            if (tags:=project_tags(row)) is not None:row['allowed_tags']=sorted(tags)
        item['special_projects']=rows
        rel=item['relation']
        routes=item['original_routes']
        options={a['icon_path']:a for a in rel['options']}
        choices=set()
        for row in rows:
            eq,arch=row['equipment'],row['archetype']
            scope=row.get('scope')
            prefix=scope+'_' if re.fullmatch('[A-Z][A-Z0-9]{2}',scope or '') else ''
            tokens=[]
            if row.get('icon'):tokens.append((row['icon'],row['site']))
            if row['link']=='graphic_db.models' and not tokens and scope and eq!=arch and not row.get('filtered'):
                if self.models[scope,arch]=={item['entity']}:
                    tokens.extend((p['icon'],location(p)) for p in self.icons[scope,eq])
            variant='context' in row
            if not tokens and not variant and eq:
                for key in dict.fromkeys([eq,arch]):
                    if not key:continue
                    definition=unique(self.definitions.get(key,[]))
                    if token:=definition.get('icon'):tokens.append((token,location(definition)))
                    for p in dict.fromkeys([prefix,'']):
                        token='GFX_'+p+key+'_medium'
                        if model_icon_candidate(lookup(token),unscoped=not p):
                            tokens.append((token,location(definition) or location(row)))
                            break
                    if tokens:break
            for token,site in tokens:
                candidate=dict(icon=token,**site)
                row.setdefault('icons',[]).append(candidate)
                if found:=lookup(token):
                    if not model_icon_candidate(found):continue
                    path=found['icon_path']
                    candidate.update(icon_path=path,icon_layer=found['icon_layer'])
                    choices.add(path)
                    options.setdefault(path,dict(candidate,stage='特殊项目',rank=2))
                else:choices.add(None)
            keys=[row.get('preset'),item['entity'],item['entity'].removesuffix('_entity'),eq,row.get('unit'),arch,row.get('viaTech'),row.get('module'),row['project']]
            for lang,field in [('english','en'),('simp_chinese','zh')]:
                labels=names.get(lang,{})
                for key in dict.fromkeys(k for k in keys if k):
                    for k in dict.fromkeys([prefix+key,key] if key in (eq,arch) else [key]):
                        if any(label_disputes(labels,k)):
                            row.setdefault('conflicts',[]).append(k)
                            break
                        if val:=translated(labels,k):
                            row.setdefault(field,[]).append(val)
                            break
        rel['options']=sorted(options.values(),key=lambda a:a['rank'])
        # A design in a conditional branch alone cannot set global defaults. A separate
        # equipment registration can confirm its DDS, even in the opposite DLC branch.
        independent=any('context' not in r for r in rows)
        confirmed=any('context' not in r and any(i.get('icon_path') for i in r.get('icons',()))
                      and not r.get('filtered') for r in rows)
        explicit={r.get('dds') for r in routes if r.get('icon')}
        if confirmed and not rel.get('icon_path') and len(choices)==1 and None not in choices:
            if not explicit-choices and not any(r.get('conflicts') or r['kind'].endswith('.optional_assets') for r in routes):
                rel.update(options[next(iter(choices))])
        for lang,key,field in [('english','en','name_en'),('simp_chinese','zh','name_zh')]:
            if rel.get(field) or any(r.get('conflicts') for r in rows+routes):continue
            # Prefer an exact model label over different family labels across registrations.
            model_keys={item['entity'],item['entity'].removesuffix('_entity')}
            model_names={a['value'] for r in rows for a in r.get(key,[]) if a['key'] in model_keys}
            if len(model_names)==1 and independent:
                rel[field]=next(iter(model_names))
                continue
            # Project titles are evidence, never a replacement for an equipment name.
            values_={label['value'] for r in rows if 'context' not in r for label in r.get(key,[])
                     if label['key']==r['equipment']}
            if len(values_)==1:
                rel[field]=next(iter(values_))
                rel['labels'].extend(dict(lang=lang,key=label['key'],value=label['value'])
                    for r in rows for label in r.get(key,[]) if label['value']==rel[field]
                    and not any(x['key']==label['key'] and x['lang']==lang for x in rel['labels']))

