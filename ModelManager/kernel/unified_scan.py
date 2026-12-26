"""Build one model catalog and resource inventory from the same mounted graph."""
import json
import re
from collections import defaultdict, Counter
from pathlib import Path
from hio4_asset_resources import AssetWorkspace
from hio4_source_graph import SourceGraph
from hio4_source_catalog import catalog_source
from hio4_source_icons import resolve_designer_icon
from hio4_tier_plan import catalog as tier_catalog, identity


def registry(root,dependencies=(),issues=None):
    root=Path(root)
    if root.name.lower()=='gfx':
        root=root.parent
    from mod_export import metadata_dir
    path=metadata_dir(root)/'cards.tsv'
    cards=defaultdict(list)
    for line,raw in enumerate(path.read_text('utf-8-sig').splitlines() if path.is_file() else [],1):
        if not raw.strip() or raw.lstrip().startswith('#'):
            continue
        parts=raw.split('\t')
        if len(parts)!=6 or not parts[-1].isdigit():
            raise ValueError(f'cards.tsv 第 {line} 行需要六列和整数权重')
        equipment,role,base,entity,icon,weight=parts
        cards[entity].append(dict(equipment=equipment,archetype=role,base=base,
            entity=entity,icon=icon,weight=int(weight),file=path.relative_to(root).as_posix(),line=line))
    from original_routes import localisation
    return cards,localisation([*dependencies,root],issues)


def group_models(rows,graph):
    """Collapse equivalent resolved aliases, preserving different registrations."""
    from hio4_source_graph import declaration_signature,file_digest,file_stamp
    from hashlib import sha256
    seen={}
    kept=[]
    for row in rows:
        kept.append(row)
        if row.get('attachments') or row.get('component_only') or row.get('component_users'):
            from source_components import assembly_key
            if key:=assembly_key(row,graph):row['model_key']=key
            continue
        if (row['status']!='resolved' or not row.get('pdxmesh') or row.get('requires_attach_choice')
                or row.get('plugin_card') or row.get('entry_confirmation')):
            continue
        try:
            mesh=graph.effective_view('pdxmesh',row['pdxmesh'])['nodes']
            entity=graph.effective_view('entity',row['entity'])['nodes']
            if not any(x['relative'].lower().endswith('.mesh') for x in row['physical_files']):continue
            files=sorted(('.mesh' if x['relative'].lower().endswith('.mesh') else x['relative'].lower(),
                          file_digest(*file_stamp(x['path'])).hex())
                         for x in row['physical_files'])
        except (KeyError,OSError,ValueError):
            continue
        def signature(nodes,ignored):
            return declaration_signature([n for n in nodes if n['key'] not in ignored])
        # Never treat a common mesh as proof of shared paint, animation or equipment.
        evidence=[{k:v for k,v in e.items() if k not in ('line','file','entity')}
                  for e in row['memberships']]
        c=row.get('classification',{})
        if c.get('conflicts') or row.get('auxiliary_refs'):continue
        # Pure sprite aliases share a model. Keep their individual registration sites.
        sprite_only=bool(evidence) and all(e.get('kind')=='unit.sprite' for e in evidence) and not (
            row.get('original_routes') or row.get('attachments') or row.get('special_projects') or
            any(l.get('kind')!='map_entity' for l in row.get('source_relinks',[])))
        if sprite_only:
            evidence=[{k:v for k,v in e.items() if k!='country'} for e in evidence]
        payload=[c.get('country'),c.get('role'),row.get('entry_category'),row.get('default_selected'),
                 signature(entity,('name','clone','pdxmesh')),signature(mesh,('name','clone','file')),
                 files,evidence,row.get('relation'),row.get('original_routes')]
        if row.get('special_projects') or row.get('special_modules'):
            payload.extend([row.get('special_projects'),row.get('special_modules')])
        key=sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()
        row['model_key']=key
        leader=seen.setdefault((key,row.get('physical_id')),row)
        if leader is not row:
            alias={k:row[k] for k in ('entity','source','source_relinks','memberships','original_routes',
                'pdxmesh','mesh_file','entity_chain','special_projects','special_modules','inherited_visual') if row.get(k)}
            if c.get('sprite_link') and not row.get('memberships') and not row.get('original_routes'):
                alias['sprite_evidence']={k:c[k] for k in ('sprite_link','entity_tag','users','role','scopes') if k in c}
            leader.setdefault('aliases',[]).append(alias)
            for field in ('users','scopes'):
                leader['classification'][field]=sorted(set(leader['classification'][field])|set(c[field]))
            kept.pop()
    for row in kept:
        if row.get('aliases'):
            # Across imports, the same leaders with different sets of users are distinct registrations.
            signature=[row['model_key'],row['classification']['users'],row['classification']['scopes'],
                       sorted(a['entity'] for a in row['aliases'])]
            row['model_key']=sha256(json.dumps(signature).encode()).hexdigest()
    return kept


def scan(query, index_path, project, routes, notes, countries=()):
    physical=query.get('group_models') and not query.get('game_entity')
    graph=SourceGraph(query['source_path'],query['dependency_roots'],index_path=index_path,asset_mode=True,
                      track_overrides=bool(physical))
    selected = query.get('batch_entities')
    if selected is not None:
        if (not physical or not isinstance(selected,list) or not selected or
                not all(isinstance(name,str) and name for name in selected)):
            raise ValueError('请至少勾选一个实体')
        selected = set(selected)
        if not selected <= graph.primary_entities:
            raise ValueError('来源实体已变化，请重新读取实体列表')
    if physical:
        from physical_index import PhysicalIndex,finish
        from official_appearances import options, classify
        mode, game = options(query, graph.roots)
        index=PhysicalIndex(graph, discover_combinations=bool(game))
    catalog=catalog_source(dict(query,trace_relationships=True),graph=graph)
    cards,names=registry(query['source_path'],graph.roots[:-1],graph.errors)
    host=project.get('model_import',{}).get('host_kind','vanilla')
    tiers=tier_catalog(host)
    mapping=defaultdict(list)
    for route in routes:
        role=route['archetype']
        for tier in tiers.get(role,{}).get('tiers',[]):
            mapping[role,tier['equipment']].append((route,tier))
    labels={str(p):p.name for p in graph.roots}
    ws=AssetWorkspace(graph,labels,query['source_path'],notes)
    # Only selected DLC entries should be enumerated when browsing the game library.
    entries=ws.entries() if not query.get('game_entity') else [
        dict(kind='entity',name=query['game_entity'],source='gfx')]
    paths={e['name'].casefold() for e in entries if e['kind']=='image'}
    from scan_relations import enrich,icon_options
    from original_routes import describe
    from source_classification import Classifier
    classifier=Classifier(graph,project,countries)
    choices_by_path,lookup=icon_options(graph,entries)
    seen=set()
    for item in catalog['rows']:
        entity=item['entity']
        enrich(item,names,lookup)
        describe(item,names,lookup,graph)
        graph.special_sources.enrich(item,names,lookup)
        # Special-only tiers identify host families but never create an ordinary technology pin.
        for record in item.get('special_projects',[]):
            roles={role for role,spec in tiers.items() for slot in spec.get('special',[])
                   if slot['equipment']==record['equipment'] and slot['project']==record['project']}
            if len(roles)==1:record['host_role']=next(iter(roles))
        if entity not in cards:
            classifier.classify(item)
            # Only a unique equipment registration can pick a concrete host technology.
            direct={e.get('equipment') for e in item['memberships'] if e.get('equipment')}
            candidates=[(role,tier) for (role,eq),rows in mapping.items() if eq in direct for _,tier in rows]
            if len(candidates)==1:
                role,tier=candidates[0]
                item['host_tier']=dict(host=host,archetype=role,pin=identity(tier),
                    technology=tier['technology'],equipment=tier['equipment'])
        if entity not in cards:continue
        seen.add(entity)
        item['card_entry']=True
        matches=[(c,e) for c in cards[entity] for e in item['memberships']
                 if e.get('equipment')==c['equipment'] and e.get('country')]
        choices={(c['line'],e['country']):(c,e) for c,e in matches}
        if len(choices)!=1:
            item['issues'].append('cards.tsv 与模型池的国家或装备登记不唯一')
            item['status']='partial'
            continue
        c,e=next(iter(choices.values()))
        c=dict(c,country=e['country'],host=host)
        key=entity.removeprefix('H4M_').removesuffix('_entity')
        for lang,field in [('english','name_en'),('simp_chinese','name_zh')]:
            c[field]=next((names[lang][k] for k in ('H4_PICK_'+key,key,entity) if names[lang].get(k)),'')
        # Only the original declaration can identify a catalog role. The
        # destination may have no matching chassis, or several of them.
        roles=classifier.source_roles.get(c['archetype'],set())
        if len(roles)==1:c['reality']=next(iter(roles))
        candidates=mapping[c['archetype'],c['equipment']]
        if len(candidates)==1:
            r,t=candidates[0]
            c.update(route_uid=r['route_uid'],technology=t['technology'],year=t['year'],pin=identity(t))
        else:
            c['warning']='当前项目未找到唯一的装备与科技，请核对宿主或手动定位'
        try:
            info=resolve_designer_icon(graph,c['icon'])
            with Path(info['path']).open('rb') as f:
                if f.read(4)!=b'DDS ':raise ValueError('图标不是 DDS')
            if (lookup(c['icon']) or {}).get('generic_game_icon'):
                raise ValueError('原版通用图标不能作为型号匹配')
            c.update(icon_path=info['relative'],icon_layer=info['layer'])
            if info['relative'].casefold() not in paths:
                entries.append(dict(kind='image',name=info['relative'],source=info['relative']))
                paths.add(info['relative'].casefold())
        except (ValueError,OSError,KeyError) as error:
            c['icon_warning']='图标无法解析 '+c['icon']+' '+str(error)
        item['plugin_card']=c
        item['memberships'].append(dict(c,kind='hio4.cards'))
    from import_roles import propagate
    propagate(catalog['rows'])
    if missing:=set(cards)-seen:
        notes.append(dict(name='cards.tsv · '+', '.join(sorted(missing)[:5]),status='missing'))
    inventory=[]
    for e in entries:
        result=ws.resolve(e)
        inventory.append(dict(e,status=result['status'],files=len(result['files']),issues=len(result['issues'])))
    from source_components import organize
    catalog['components']=organize(catalog['rows'],query.get('game_entity'))
    if physical:
        index.link(catalog)
    if selected is not None:
        # Resolve all references first, but never let an unchecked alias become
        # the representative of a selected model during subsequent grouping.
        catalog['rows'] = [r for r in catalog['rows'] if r['entity'] in selected]
    catalog['counts']=dict(Counter(r['category'] for r in catalog['rows']))
    catalog['selected_entries']=[dict(entity=r['entity']) for r in catalog['rows'] if r['default_selected']]
    catalog['entry_audit']=classifier.report()
    if query.get('group_models'):
        rows=catalog['rows']
        catalog['rows']=group_models(rows,graph)
        if physical:
            from registration_groups import fold
            fold(catalog)
            from appearance_groups import consolidate
            consolidate(catalog,graph.roots,project)
        catalog['duplicates']=len(rows)-len(catalog['rows'])
        if physical:
            classify(catalog, index, mode, game, index_path)
            finish(catalog)
    projects=graph.special_sources
    catalog['special_summary']=dict(source_projects=sum(p['layer']==projects.rank for p in projects.projects.values()),
        source_linked=sorted({p['project'] for r in catalog['rows'] for p in r.get('special_projects',[]) if p['layer']==projects.rank}),
        linked_projects=sorted({p['project'] for r in catalog['rows'] for p in r.get('special_projects',[])}),
        models=sum(bool(r.get('special_projects')) for r in catalog['rows']))
    from review_candidates import build
    build(catalog['rows'],names,choices_by_path,lookup,graph)
    catalog['icon_choices']=choices_by_path
    catalog['resources']=dict(entries=inventory,issues=sum(x['issues'] for x in inventory),
        counts=dict(Counter(x['kind'] for x in entries)),parse_errors=len(graph.errors),
        cached_declarations=graph.index_cache_hits,dependency_notes=notes)
    catalog['resource_query']=dict(source_path=query['source_path'],dependency_roots=query['dependency_roots'],
        game_root='',use_game=False)
    catalog['plugin_count']=sum(map(len,cards.values()))
    from local_review import catalog_conflicts,check_icons
    catalog['review_issues']=[]
    catalog['ai_review']=check_icons(list(catalog_conflicts(catalog['rows'],graph)),graph.roots,catalog['review_issues'])
    return catalog


def apply_card(model, route):
    card=model['source_inventory'].get('plugin_card')
    if not card:
        if (tier:=model['source_inventory'].get('host_tier')) and not model['source_inventory'].get('registration_group'):
            model['tech_choices']={tier['host']:{tier['archetype']:tier['pin']}}
        rel=model['source_inventory'].get('relation',{})
        for field in ('name_en','name_zh'):
            if rel.get(field):model[field]=model['pending_family'][field]=rel[field]
        return
    family=model['pending_family']
    model['name_en']=card['name_en'] or model['source_entity']
    model['name_zh']=card['name_zh']
    family.update(name_en=model['name_en'],name_zh=model['name_zh'])
    if card.get('reality'):model.update(reality_role=card['reality'],role_origin='local')
    if not card.get('route_uid') or not route:
        model.update(route_uid='',route_uids=[],import_selected=False,routes_unlocked=True)
        return
    if not card.get('reality'):
        family.update(major_class=route['major_class'],subrange=route['subrange'])
    model.update(route_uid=route['route_uid'],route_uids=[route['route_uid']],routes_unlocked=True,
        tech_choices={card['host']:{card['archetype']:card['pin']}},
        reference_game_positions=[card['archetype']],preferred_default=card['weight']%100==99)


def materialize(data,parent):
    """Copy selected files and the declarations needed to reopen them, never the entire Mod."""
    import shutil,uuid
    from hio4_source_graph import render, game_resource_path
    root=parent/'selected_files'/str(uuid.uuid4())
    root.mkdir(parents=True,exist_ok=False)
    graphs={}
    definitions={}
    paths={}
    def copy_file(info):
        rel,_=game_resource_path(info['relative'])
        dest=root/rel
        source=Path(info['path'])
        if not dest.resolve().is_relative_to(root.resolve()):raise ValueError('无效的资源路径')
        if dest.exists():
            if dest.read_bytes()!=source.read_bytes():raise ValueError('同名文件冲突 '+rel)
            return
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(source,dest)
    try:
        for m in data['models']:
            if not m.get('import_selected') or m.get('deleted'):continue
            recipe=m['source_recipe']
            key=(recipe['source_path'],*recipe['dependency_roots'])
            if key not in graphs:
                g=SourceGraph(key[0],key[1:],asset_mode=True)
                graphs[key]=AssetWorkspace(g,{str(p):p.name for p in g.roots},key[0],[])
            ws=graphs[key]
            if m.get('source_mesh_override'):raise ValueError('替换网格时请先使用引用模式')
            result=ws.resolve(dict(kind='entity',name=recipe['entity'],source=''))
            if result['issues']:
                raise ValueError('复制前请先解决资源依赖 '+m['source_entity']+' '+str(result['issues'][0]['reference']))
            for f in result['files']:copy_file(f)
            for item in result['declarations']:
                rel,_=game_resource_path(item['relative'])
                token=(item['kind'],item['name'])
                code=item['node']['key']+' = {\n'+render(item['node']['value'])+'\n}'
                if token in definitions and definitions[token]!=code:raise ValueError('资源声明冲突 '+item['name'])
                if token not in definitions:
                    definitions[token]=code
                    paths.setdefault(rel,[]).append(code)
            from scan_relations import selected_icon
            icon=selected_icon(m)
            if icon and icon.get('icon_path'):
                copy_file(resolve_designer_icon(ws.graph,icon['icon_path']))
            elif icon is None:
                for e in m['source_inventory']['memberships']:
                    if not e.get('icon'):continue
                    try:info=resolve_designer_icon(ws.graph,e['icon'])
                    except ValueError:continue
                    copy_file(info)
                    e['icon']=info['relative']
            recipe.update(source_path=str(root),dependency_roots=[])
            for src in data['sources']:
                if src['source_uid']==m['source_uid']:src.update(root_path=str(root),name='项目资源')
        for rel,codes in paths.items():
            p=root/rel
            if not p.resolve().is_relative_to(root.resolve()) or p.exists():raise ValueError('声明路径冲突 '+rel)
            p.parent.mkdir(exist_ok=True,parents=True)
            p.write_text('\n'.join(codes),'utf8')
        return root
    except Exception:
        shutil.rmtree(root,ignore_errors=True)
        raise


def mount_sources(db,q):
    from hio4_asset_resources import mount_zip
    import shutil,uuid
    from zipfile import ZipFile
    base=Path(db.execute('PRAGMA database_list').fetchone()[2]).parent/'selected_files'
    managed=[]
    def mount(raw):
        path=Path(raw)
        if not path.is_file() or path.suffix.lower()!='.zip':return raw
        base.mkdir(exist_ok=True)
        target=base/str(uuid.uuid4())
        managed.append(target)
        mount_zip(path,target)
        # Registry and localisation are outside the standard resource folders.
        with ZipFile(path) as z:
            for entry in z.infolist():
                parts=entry.filename.replace('\\','/').split('/')
                if '..' in parts or any(':' in p for p in parts) or entry.is_dir():continue
                if len(parts)>1 and parts[0] not in ('localisation','hoi4','hio4','common','events','history'):parts=parts[1:]
                name='/'.join(parts)
                if name not in ('descriptor.mod','hoi4/cards.tsv','hio4/cards.tsv') and not re.fullmatch(r'(localisation/[\w/ .-]+\.yml|(?:common|events|history)/[\w/ .-]+\.txt)',name):continue
                out=target/name
                if not out.resolve().is_relative_to(target.resolve()) or entry.file_size>32*1024*1024:raise ValueError('ZIP 登记文件无效')
                out.parent.mkdir(exist_ok=True,parents=True)
                with z.open(entry) as a,out.open('xb') as b:shutil.copyfileobj(a,b)
        return str(target)
    try:
        return dict(q,source_path=mount(q.get('source_path','')),dependency_roots=[mount(p) for p in q.get('dependency_roots',[])],
                    staged_roots=[str(p) for p in managed])
    except Exception:
        for p in managed:shutil.rmtree(p,ignore_errors=True)
        raise

