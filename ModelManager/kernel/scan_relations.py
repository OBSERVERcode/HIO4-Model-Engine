"""Static links only. Never pair by list order, fuzzy spelling or maximum weight."""
from collections import defaultdict
from pathlib import Path
import re
from hio4_source_scan import parse, walk, scalar, fields
from source_layers import scripts
from hio4_source_icons import generic_game_icon, model_icon_candidate, resolve_designer_icon


def atoms(nodes, key):
    return [a['value'] for group in fields(nodes,key) if isinstance(group,list)
            for a in group if a['key'] is None and isinstance(a['value'],str)]


def collect(graph, memberships, errors, country, selected=None):
    """Follow direct type definitions and technology grants before catalog expansion."""
    from audit_entries import USES, PATTERN
    from collections import Counter
    graph.source_cultures={}
    graph.reference_counts=Counter()
    graph.design_uses=defaultdict(list)
    definitions, unlocks, grants, sprites = (defaultdict(list) for _ in range(4))
    duplicates=[]
    projects=graph.special_sources
    projects.effects={e['context']['effect'].lower() for entries in memberships.values() for e in entries
                      if e.get('context',{}).get('effect')}
    for layer,rel,path in scripts(graph):
        inherited=layer!=len(graph.roots)-1
        try:
            text=path.read_text('utf-8-sig')
            if not PATTERN.search(text) and not re.search(r'\b(?:equipments|duplicate_archetypes|technologies|sub_units|set_technology|enable_equipments|project_output|unit_model)\s*=',text):continue
            nodes=parse(text)
        except (OSError,ValueError,RecursionError) as exc:
            errors.append(dict(file=rel,layer=layer,error=str(exc)))
            continue
        projects.script(nodes,rel,layer)
        tech_nodes={id(t) for group in fields(nodes,'technologies') if isinstance(group,list) for t in group}
        for node in walk(nodes):
            data=node['value']
            if node['key'] in USES:
                graph.reference_counts[node['key']]+=1
                history=re.match(r'^history/(?:countries|units)/([A-Z0-9]{3})(?=[ _.-])',rel)
                if history and isinstance(data,list):
                    design=scalar(data,'equipment_version') or scalar(data,'equipment_variant')
                    eq=scalar(data,'type')
                    if eq and design:
                        graph.design_uses[history[1],eq,design].append(dict(kind=node['key'],file=rel,
                            layer=layer,line=node['line']))
            if node['key'] in ('graphical_culture','graphical_culture_2d') and isinstance(data,str):
                graph.source_cultures.setdefault(rel.casefold(),{})[node['key']]=data
            if not isinstance(data,list):continue
            site=dict(file=rel,line=node['line'],layer=layer,inherited=inherited)
            kind=node['key']
            if kind in ('equipments','duplicate_archetypes','sub_units'):
                for e in data:
                    key,body=e['key'],e['value']
                    if not key or not isinstance(body,list):continue
                    if kind=='sub_units':
                        for need in fields(body,'need'):
                            if isinstance(need,list) and (sprite:=scalar(body,'sprite')):
                                for n in need:sprites[n['key']].append(sprite)
                    else:
                        if kind=='duplicate_archetypes':
                            duplicates.append((key,body,rel,e['line'],layer))
                        definitions[key].append(dict(site,line=e['line'],kind='equipment',
                            types=atoms(body,'type') or ([scalar(body,'type')] if scalar(body,'type') else []),
                            **{k:scalar(body,k) for k in ('archetype','parent','sprite','visual_level','year','model','icon','derived_variant_name','variant_name','picture','family','alias')}))
            if kind=='set_technology':
                match=re.match(r'^history/(?:countries|units)/([A-Z0-9]{3})(?=[ _.-])',rel)
                for grant in data:
                    if grant['key'] and grant['value'] in ('1','yes'):
                        grants[grant['key']].append(dict(site,kind='set_technology',technology=grant['key'],
                            history_tag=match[1] if match else None))
            if id(node) not in tech_nodes:continue
            for equipment in atoms(data,'enable_equipments'):
                unlocks[equipment].append(dict(site,kind='technology.enable_equipments',technology=kind,
                    year=scalar(data,'start_year'),icon=scalar(data,'icon'),model=scalar(data,'model')))
    # Reconstruct only evidenced children. The type's display name is not a per-model name.
    by_arch=defaultdict(set)
    for eq,rows in definitions.items():
        for row in rows:
            if row.get('archetype'):by_arch[row['archetype']].add(eq)
    for target,body,rel,line,layer in duplicates:
        source=scalar(body,'archetype')
        if not source:continue
        mapping={n['key']:n['value'] for group in fields(body,'variant_name') if isinstance(group,list)
                 for n in group if n['key'] and isinstance(n['value'],str)}
        replacements=[atoms(v,'find_and_replace') for block in fields(body,'for_each') if isinstance(block,list)
                      for v in fields(block,'variant_name') if isinstance(v,list)]
        for base in sorted(by_arch.get(source,())):
            if not base.startswith(source+'_'):continue
            derived=target+base[len(source):]
            if derived in definitions:continue
            variant=mapping.get(derived)
            if not variant and len(replacements)==1 and len(replacements[0])==2 and replacements[0][0]:
                variant=derived.replace(*replacements[0])
            definitions[derived].append(dict(kind='equipment',file=rel,line=line,layer=layer,archetype=target,
                duplicate_of=base,variant_name=variant,sprite=None,visual_level=None))
            for tech in unlocks.get(base,()):
                unlocks[derived].append(dict(tech,duplicate_of=base))
    projects.index(definitions)
    for rows in definitions.values():
        for row in rows:row.pop('types',None)
    # Native lookup is exact sprite + visual level, optionally scoped to a country.
    suffixes=defaultdict(list)
    for entity in ([selected] if selected else graph.primary_entities):
        base=entity.removesuffix('_entity')
        suffixes[base].append((entity,None))
        if re.match(r'^[A-Z0-9]{3}_',base):suffixes[base[4:]].append((entity,base[:3]))
    def add(entity,e):
        if ('entity',entity) not in graph.index:entity+='_entity'
        if ('entity',entity) not in graph.index:return
        if country and country!=e.get('country') and not entity.startswith(country+'_'):return
        if e not in memberships[entity]:memberships[entity].append(e)
    from hio4_source_build import ROUTE_SPECS
    for arch,_,sprite,_ in ROUTE_SPECS.values():
        if sprite:sprites[arch].append(sprite)
    for key,items in definitions.items():
        for d in items:
            arch=d['archetype'] or key
            inherited=definitions.get(arch,[])
            sprite=d['sprite'] or (inherited[0].get('sprite') if len(inherited)==1 else None)
            for token in set([sprite] if sprite else [arch,*sprites.get(arch,[])]):
                if not d['visual_level']:continue
                for entity,tag in suffixes.get(token+'_'+d['visual_level'],[]):
                    add(entity,dict(d,kind='equipment.visual_level',country=tag,equipment=key))
    for key,items in unlocks.items():
        for tech in items:
            if tech['model'] and (not tech['inherited'] or tech['model'] in graph.primary_entities
                                  or tech['model']+'_entity' in graph.primary_entities):
                add(tech['model'],dict(tech,equipment=key,country=None))
    physical = getattr(graph, 'physical_scan', None)
    extra = physical.separate(memberships) if physical else {}
    for entity,links in [*memberships.items(), *extra.items()]:
        if selected and entity!=selected:continue
        def extend(record):
            if extra.get(entity) is not links:
                add(entity,record)
            elif record not in links:
                links.append(record)
        seen=set()
        for e in list(links):
            key=e.get('equipment')
            if not key:continue
            pair=key,e.get('country')
            if pair in seen:continue
            seen.add(pair)
            for d in [*definitions.get(key,[]),*unlocks.get(key,[])]:
                extend(dict(d,equipment=key,country=e.get('country')))
                if d.get('technology'):
                    # A different country's history does not prove this recipient has the technology.
                    possible=[g for g in grants.get(d['technology'],[]) if not g['history_tag']]
                    for grant in grants.get(d['technology'],[]):
                        if grant['history_tag'] and grant['history_tag']==e.get('country'):
                            extend(dict(grant,equipment=key,country=e.get('country')))
                    if possible:
                        extend(dict(possible[0],equipment=key,country=e.get('country'),
                                        unscoped_count=len(possible)))


def icon_options(graph,entries):
    available={}
    cache={}
    def lookup(token):
        if not token:return None
        if token in cache:return cache[token]
        cache[token]=None
        try:
            info=resolve_designer_icon(graph,token)
            path=Path(info['path'])
            with path.open('rb') as f:
                if f.read(4)!=b'DDS ':return None
            rel=info['relative']
            meta=available.setdefault(rel,dict(icon_path=rel,icon_layer=info['layer'],dependency=info['layer']!=len(graph.roots)-1,aliases=[]))
            if info['layer'] in graph.game_layers:
                meta['game_asset']=True
                if generic_game_icon(graph,info):meta['generic_game_icon']=True
            if info.get('content_package'):
                meta['package']=Path(info['content_package']).relative_to(graph.roots[info['layer']]).as_posix()
            if token!=rel and token not in meta['aliases']:meta['aliases'].append(token)
            cache[token]=meta
            return meta
        except (OSError,ValueError,KeyError):return None
    for e in entries:
        if e['kind'] in ('image','spritetype'):lookup(e['name'])
    for key,info in graph.files.items():
        if info['layer']==len(graph.roots)-1 and '/graphic_db/' in key and key.endswith('.txt'):
            try:
                for node in walk(parse(Path(info['path']).read_text('utf-8-sig'))):
                    if node['key']=='icons' and isinstance(node['value'],list):
                        for a in node['value']:
                            if isinstance(a['value'],str):lookup(a['value'])
            except (OSError,ValueError,RecursionError):
                pass  # Already reported by the catalog reader.
        if info['layer']==len(graph.roots)-1 and key.endswith('.dds') and key.startswith(('gfx/interface/equipment/','gfx/interface/technologies/','gfx/interface/equipmentdesigner/')):
            lookup(info['relative'])
    for (kind,name),items in graph.index.items():
        if kind=='spritetype' and items[-1]['layer']==len(graph.roots)-1 and name.endswith(('_medium','_small','_large')):lookup(name)
    return available,lookup


def enrich(item,names,lookup):
    links=item['memberships']
    entity=item['entity']
    tags={e['country'] for e in links if e.get('country') not in (None,'default')}
    tag=next(iter(tags)) if len(tags)==1 else ''
    options={}
    keys=defaultdict(list)
    def name(rank,key):
        if key and key not in keys[rank]:keys[rank].append(key)
    def icon(rank,token,stage,site,*,unscoped=False):
        if not token:return
        found=lookup(token)
        # Keep host evidence available to original_routes and manual selection.
        if model_icon_candidate(found,unscoped=unscoped):
            rel=found['icon_path']
            if rel not in options or options[rel]['rank']>rank:
                options[rel]=dict(rank=rank,stage=stage,icon=token,file=site.get('file',''),line=site.get('line',0),
                                  icon_path=rel,icon_layer=found['icon_layer'])
    name(1,entity)
    name(2,entity.removesuffix('_entity'))
    for e in links:
        equipment=e.get('equipment')
        tech=e.get('technology')
        name(0,e.get('source_name'))
        if derived:=e.get('derived_variant_name'):
            if tag:
                name(1,tag+'_'+derived)
                icon(7,'GFX_'+tag+'_'+derived+'_medium','派生名',e)
            name(2,derived)
            icon(8,'GFX_'+derived+'_medium','派生名',e)
        if e.get('icon'):icon(4 if tech else 0,e['icon'],'科研' if tech else '登记',e)
        for key,rank,stage in [(equipment,3,'生产'),(tech,5,'科研'),(e.get('archetype'),7,'装备族')]:
            if not key:continue
            for i,prefix in enumerate(([tag+'_',''] if tag else [''])):
                token=prefix+key
                name(rank+i,token)
                icon(rank+i,'GFX_'+token+'_medium',stage,e,unscoped=not prefix)
    relation=dict(options=sorted(options.values(),key=lambda x:x['rank']),labels=[])
    for lang,field in [('english','name_en'),('simp_chinese','name_zh')]:
        lookup_name=names.get(lang,{})
        for rank in sorted(keys):
            values=set()
            for key in keys[rank]:
                value=lookup_name.get(key)
                if not value and rank==0 and (' ' in key or '-' in key) and lang=='english':value=key
                if not value:continue
                for _ in range(5):
                    new=re.sub(r'\$([\w.:-]+)\$',lambda m:lookup_name.get(m[1],m[0]),value)
                    if new==value:break
                    value=new
                if '$' in value:continue
                values.add(value)
                relation['labels'].append(dict(lang=lang,key=key,value=value))
            if values and field not in relation:
                relation[field]=next(iter(values)) if len(values)==1 else ''
    if options:
        first=relation['options'][0]
        if sum(o['rank']==first['rank'] for o in options.values())==1:relation.update(first)
        else:relation['ambiguous']=True
    item['relation']=relation


def selected_icon(model):
    inv=model['source_inventory']
    if 'manual_icon' in model:
        return dict(icon_path=model['manual_icon'],icon=model['manual_icon'],file='手动指定',line=0)
    return inv.get('plugin_card') or inv.get('relation')


def check_choice(model,draft):
    from original_routes import import_rules
    import_rules(model)
    if model.get('manual_icon') and model['manual_icon'] not in (draft.get('catalog') or {}).get('icon_choices',{}):
        raise ValueError('请从本批扫描结果中指定图标')

