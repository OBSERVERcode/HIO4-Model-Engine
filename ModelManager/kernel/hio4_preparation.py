import project_layers
from hio4_portable import storage_dumps, storage_loads
"""Persistent import workspace, isolated from authoritative project until merge."""
import copy
import re
import os
import json
import uuid
import shutil
import sqlite3
from contextlib import closing
from pathlib import Path
from hio4_core import load, save, validate, new_uid, IDS
from unified_scan import scan, apply_card
from hio4_source_graph import SourceGraph
from hio4_source_build import binding_spec, model_bindings, project_binding, route_for_equipment
from hio4_bindings import sync_bindings
from scan_priority import fill_roles
from hio4_host_profiles import effective_routes, roles_by_id
from hio4_source_icons import DesignerIconRegistrar, select_designer_icon


def can_classify(model):
    return bool(model.get('reality_role'))


def can_bind(model):
    # A game-only registration may be usable even without a real role.
    return bool(model.get('route_uid') and not model.get('mapping_disabled') and
                (can_classify(model) or model.get('routes_unlocked') or model.get('source_inventory',{}).get('plugin_card')))


def import_identity(model,country,keep):
    # Only fold untouched, independent copies. Distinct icon choices and assignments survive.
    if (model.get('deleted') or model.get('source_mesh_override') or model.get('target_family_uid')
            or model.get('cross_rules') or model.get('original_choices') or not model.get('is_base')):
        return None
    from scan_relations import selected_icon
    inv=model.get('source_inventory') or {}
    key=inv.get('model_key')
    if not key:return None
    # Compare the labels that will actually survive save/load. Source entity
    # IDs and physical registration keys must retain their original spelling.
    from hio4_designation import spelling, designation_first
    en=spelling(model.get('name_en'))
    zh=designation_first(spelling(model.get('name_zh')),en)
    assignment=(model.get('reality_role'),model.get('additional_roles',[]),
                None if model.get('reality_role') else sorted(model.get('route_uids') or [model.get('route_uid')]) if keep else None,
                model.get('tech_choices'))
    return (key,country,json.dumps(assignment,sort_keys=True),model.get('recipient_tag'),(selected_icon(model) or {}).get('icon_path'),
            en,zh)


def source_index_path():
    data = Path(os.environ.get('HIO4_STUDIO_DATA', Path(__file__).resolve().parents[1] / 'data'))
    return data / 'source_declarations_v1.sqlite'


def compact_inventory(inventory):
    # The builder resolves source_recipe again. Avoid round-tripping bulky,
    # read-only installation paths and runtime dependency records on every edit.
    result = {key: value for key, value in inventory.items()
              if key not in ('runtime_dependencies', 'attached_to', 'physical_files')}
    if inventory.get('registration_group',{}).get('decision'):
        # Keep raw sites in the scan. The model editor also needs every grant
        # available to the folded aliases, once per identical grant.
        projects={}
        for row in (inventory,*inventory.get('aliases',())):
            for project in row.get('special_projects',()):
                projects[json.dumps(project,sort_keys=True)]=project
        if projects:
            result['special_projects']=list(projects.values())
    result['physical_files'] = [
        {key: file[key] for key in ('relative', 'layer') if key in file}
        for file in inventory.get('physical_files', [])
    ]
    return result


def catalog_summary(catalog):
    if catalog is None:
        return None
    return {key: value for key, value in catalog.items()
            if key not in ('rows', 'resolution_notes', 'components')}


def route_source_roots(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='preparation'").fetchone():
        return []
    row = db.execute('SELECT payload FROM preparation WHERE id=1').fetchone()
    if not row:
        return []
    sources = project_layers.read(db,'preparation',row[0])['state']['models']
    return list(dict.fromkeys(path for model in sources if not model.get('deleted')
                              for path in [*model['source_recipe'].get('dependency_roots', []), model['source_recipe']['source_path']]))


def preparation_routes(routes, project=None):
    from hio4_tier_plan import catalog
    tiers=catalog(((project or {}).get("model_import") or {}).get("host_kind","vanilla"))
    by_key, discovered = {}, {}
    for route in routes:
        binding = project_binding(route)
        if binding['route'].startswith('unsupported:'):
            continue
        group=by_key.setdefault(binding['route'], [])
        if not (route.get('official_catalog_key') and any(
                other.get('official_catalog_key') and other['archetype']==route['archetype'] for other in group)):
            group.append(route)
        template = binding.get('template') or {}
        keys = [*template.get('equipment_types',[]), template.get('archetype'), template.get('parent')]
        keys += [tier.get('equipment') for tier in tiers.get(route.get('archetype'),{}).get('tiers',[])]
        for key in keys:
            if key:discovered[key.lower()] = binding['route']
    if ((project or {}).get('model_import') or {}).get('host_kind')=='utt':
        from hio4_host_profiles import PROFILES
        for key,family in PROFILES['utt']['tier_aliases'].items():
            for route in routes:
                if route.get('archetype')==family:
                    discovered[key]=project_binding(route)['route']
                    break
    return by_key, discovered


def routes_from_evidence(memberships, by_key, discovered):
    matched = {}
    for evidence in memberships:
        types = [evidence['equipment']] if evidence.get('equipment') else evidence.get('equipment_candidates', [])
        if evidence.get('archetype') and not any(route_for_equipment(k,discovered) for k in types):
            types=[evidence['archetype']]
        # A host may supply a custom route for an otherwise official family.
        routes = {discovered.get(str(key).lower()) or route_for_equipment(key, discovered) for key in types}
        if len(routes) == 1 and (key := next(iter(routes))):
            matched.update((route['route_uid'], route) for route in by_key.get(key, ()))
    return list(matched.values())


def scan_new_positions(catalog, query):
    keys = {evidence['equipment'] for item in catalog['rows'] for evidence in item['memberships']
            if evidence.get('equipment') and not route_for_equipment(evidence['equipment'])}
    if not keys:
        return []
    from hio4_named_routes import NamedRouteDiscovery
    discovery = NamedRouteDiscovery([*query.get('dependency_roots', []), query['source_path']])
    archetypes = {}
    for key in sorted(keys):
        if family := discovery.family_for(key):
            concrete = archetypes.setdefault(family, [])
            if key != family:
                concrete.append(key)
    reports = []
    for family, known in sorted(archetypes.items()):
        parent = known[0] if len(known) == 1 else None
        reports.append(discovery.discover(family, parent))
    return reports


def pending_view(state, main):
    view=copy.deepcopy(state)
    view['models']=[m for m in view['models'] if not m.get('deleted')]
    families={f['family_uid']:copy.deepcopy(f) for f in main['families'] if not f.get('deleted')}
    bases={m['family_uid']:m for m in main['models'] if m.get('is_base') and not m.get('deleted')}
    for m in view['models']:
        if m.get('deleted') or m.get('target_family_uid') or m.get('family_mode')=='existing':continue
        f=copy.deepcopy(m['pending_family']);f.update(name_en=m['name_en'],name_zh=m.get('name_zh',''))
        for k in ('reality_role','route_uid','route_uids','major_class','subrange'):
            if k in m:f[k]=copy.deepcopy(m[k])
        families[f['family_uid']]=f;bases[f['family_uid']]=m
    view['families']=[]
    included=set()
    for model in view['models']:
        target=model.get('target_family_uid');fid=target or model['pending_family']['family_uid']
        family=families.get(fid) or (model['pending_family'] if not target or model.get('deleted') else None)
        if not family:raise ValueError('目标家族不存在，请重新选择')
        model['family_uid']=fid;model['is_base']=not bool(target or model.get('family_mode')=='existing')
        if target:
            base=bases.get(fid,{})
            for k in ('reality_role','route_uid','route_uids','major_class','subrange'):
                if k in base or k in family:model[k]=copy.deepcopy(base.get(k,family.get(k)))
        if fid not in included:
            current=copy.deepcopy(family)
            if not current.get('major_class') and not current.get('reality_role'):
                current.update(major_class='X',subrange='pending',numbering_member=False)
            view['families'].append(current)
            included.add(fid)
    sync_bindings(view)
    from hio4_variant_names import sync_variant_names
    return sync_variant_names(view)


def refresh_profile(state, main):
    from hio4_host_profiles import host
    from hio4_bindings import transition
    project=state['project']
    if host(project)!=host(main['project']):
        previous=copy.deepcopy(project)
        project['model_import']=copy.deepcopy(main['project'].get('model_import') or {})
        transition(dict(project=previous),state)
    for key in ('model_import','role_links','reality_catalog_version','reality_snapshot','reality_catalog','reality_position_overrides','deleted_reality_ids',
                'classification_catalog','reality_classification_catalog','deleted_middle_keys',
                'major_labels','major_branches','classification_order','reality_middle_order'):
        if key in main['project']:
            project[key]=copy.deepcopy(main['project'][key])
        else:project.pop(key,None)


def infer_preparation_defaults(state):
    generic=next((c for c in state['countries'] if c['source_tag']=='GEN'),None)
    roles=roles_by_id(state['project'])
    for m in state['models']:
        f=m.get('pending_family',{})
        if generic and not f.get('country_uid') and not m.get('target_family_uid'):
            f['country_uid']=generic['country_uid']
        # Never reverse-map a destination route into the saved reality catalog.
        role=roles.get(m.get('reality_role'))
        if not role and not m.get('route_uid') and not m.get('target_family_uid'):
            f.update(major_class='X',subrange='pending',numbering_member=False)
        if role and not m.get('target_family_uid'):
            m.update(reality_major=role['major'],reality_group=role.get('group',''))
            f.update(major_class=role['major'],subrange=role.get('subrange') or role.get('group',''))
            for field in ('major_class','subrange'):
                if field in m:m[field]=f[field]


def clear_owned_files(db, draft, main):
    # Only delete recorded, app-owned staging folders; never a source Mod folder.
    base=(Path(db.execute('PRAGMA database_list').fetchone()[2]).parent/'selected_files').resolve()
    protected=json.dumps(main,ensure_ascii=False)
    for row in db.execute('SELECT before_json,after_json FROM changes'):protected+=''.join(row)
    removed=[]
    staged=(draft.get('catalog') or {}).get('staged_roots',[])
    for source in [*draft['state']['sources'],*({'root_path':p} for p in staged)]:
        raw=Path(source['root_path']);path=raw.resolve()
        if path.parent!=base or raw.is_symlink() or raw.is_junction():continue
        try:uuid.UUID(path.name)
        except ValueError:continue
        if str(path) in protected or str(path).replace('\\','\\\\') in protected or path.as_posix() in protected:continue
        if path.is_dir():shutil.rmtree(path);removed.append(str(path))
    return removed

def read(db, main):
    db.execute('CREATE TABLE IF NOT EXISTS preparation (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
    row = db.execute('SELECT payload FROM preparation WHERE id=1').fetchone()
    if row:
        draft = project_layers.read(db,'preparation',row[0])
        from hio4_symbols import upgrade_name_templates
        upgrade_name_templates(draft['state']['project'])
        from hio4_game_install import apply_game_default
        apply_game_default(draft['state'])
        draft['state']['routes']=copy.deepcopy(main['routes'])
        refresh_profile(draft['state'],main)
        for model in draft['state']['models']:
            if not model.get('pending_family'):
                model['pending_family']=copy.deepcopy(next(f for f in draft['state']['families'] if f['family_uid']==model['family_uid']))
            model['family_uid']=''
        draft['state']['families']=[]
        infer_preparation_defaults(draft['state'])
        sync_bindings(draft['state'])
        # Upgrade classification without overwriting previously saved user selections.
        # New scans already contain the effective graph. Never infer orphan status
        # from a partially merged draft or change legacy manual selections.
        for model in draft['state']['models']:
            model['source_inventory'] = compact_inventory(model['source_inventory'])
        draft['catalog'] = catalog_summary(draft.get('catalog'))
        return draft
    return empty_draft(main)


def empty_draft(main):
    state = copy.deepcopy(main)
    for key in ('models','families','appearances','resources','attachments','icons','sources','deployments'):
        state[key] = []
    return dict(state=state, revision=0, catalog=None)


def write(db, data, expected):
    row = db.execute('SELECT payload FROM preparation WHERE id=1').fetchone()
    if (storage_loads(row[0])['revision'] if row else 0) != expected:
        raise ValueError('预备导入已变化，请刷新后重试')
    data['revision'] = expected + 1
    with db:
        from hio4_core import backup_project
        db.execute('BEGIN IMMEDIATE')
        if row:
            current=db.execute('SELECT payload FROM preparation WHERE id=1').fetchone()
            if current!=row:raise ValueError('预备导入已变化，请刷新后重试')
            backup_project(db)
        payload=storage_dumps(data,ensure_ascii=False)
        db.execute('INSERT OR REPLACE INTO preparation VALUES(1,?)', (payload,))
        project_layers.publish(db,'preparation',payload)
    return data


def stage_selected(files,library):
    paths=[Path(p).resolve() for p in files if str(p).strip()]
    if not paths or any(not p.is_file() for p in paths):raise ValueError('请选择存在的声明、网格、贴图或动画文件')
    allowed={'.asset','.gfx','.mesh','.dds','.tga','.anim','.txt','.yml','.tsv'}
    if any(p.suffix.lower() not in allowed for p in paths):raise ValueError('逐项导入仅支持 asset/gfx/mesh/dds/tga/anim/txt/yml/tsv')
    for p in paths:
        parts=list(p.parts)
        indices=[i for i,v in enumerate(parts) if v.lower() in ('gfx','common','events','history','localisation','hoi4','hio4','interface')]
        # Keep gfx/interface and avoid matching the HIO4 workspace name.
        if indices:
            pos=indices[-1]
            if parts[pos].lower()=='interface' and pos and parts[pos-1].lower()=='gfx':pos-=1
            if parts[pos].lower() in ('hoi4','hio4') and p.name.lower()!='cards.tsv':indices=[]
            else:indices=[pos]
        rel=Path(*parts[indices[-1]:]) if indices else Path('gfx/entities' if p.suffix.lower() in ('.asset','.gfx') else 'gfx/models/units/imported')/p.name
        target=library/rel
        if target.exists() and target.read_bytes()!=p.read_bytes():raise ValueError('所选文件路径冲突: '+str(rel))
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,target)


def inherit_positions(batch, owner):
    # Only project the dependency and classification onto the in-memory batch.
    batch['routes']=copy.deepcopy(owner['routes'])
    refresh_profile(batch,owner)


def prepare_source(db,q,game_root,direct):
    """Resolve the same file layout and dependency order for batch and physical imports."""
    query = dict(q)
    if q.get('source_files'):
        library=Path(db.execute('PRAGMA database_list').fetchone()[2]).parent/'selected_files'/new_uid()
        if direct is not None:direct['staged'].append(library)
        stage_selected(q['source_files'],library)
        query['source_path']=str(library)
    if not query.get('source_path'):raise ValueError('请选择来源目录或文件')
    from hio4_asset_resources import local_workshop_dependencies
    source_root = Path(query['source_path']).resolve()
    base = Path(game_root).resolve() if game_root else None
    explicit = [Path(root).resolve() for root in query.get('dependency_roots', [])]
    mounted_base = base if not explicit or base in explicit else None
    # Project host controls the patch target, never the source mount order.
    roots = list(dict.fromkeys(explicit))
    roots = [root for root in roots if root not in (mounted_base, source_root)]
    declared, dependency_issues = local_workshop_dependencies(source_root, game_root, roots)
    query['dependency_roots'] = [str(root) for root in dict.fromkeys([mounted_base, *declared, *roots])
                                 if root and root != source_root]
    if query.get('game_entity'):
        from hio4_game_library import installed_root
        if installed_root(base, source_root) != source_root:
            raise ValueError('内置模型必须来自项目的游戏目录或已安装 DLC')
        query['dependency_roots'] = [] if source_root == base else [str(base)]
    return query,source_root,base,dependency_issues


def dispatch_preparation(db, q, *, incoming=None, direct=None):
    main = load(db)
    if incoming is None and q.get('positionOwner'):
        with closing(sqlite3.connect(Path(q['positionOwner']).as_uri()+'?mode=ro',uri=True)) as parent:
            parent.execute('PRAGMA trusted_schema=OFF')
            inherit_positions(main,load(parent))
    # Cross-project transfers supply a separate draft. Never replace the destination's workspace.
    if incoming is not None:
        if q['action']!='preparation_merge':raise ValueError('跨项目操作无效')
        draft=dict(state=incoming,revision=0,catalog=None)
        infer_preparation_defaults(incoming)
        sync_bindings(incoming)
    elif direct is not None:
        draft = empty_draft(main)
    else:
        draft = read(db, main)
    action = q['action']
    if action == 'preparation_load':
        return draft
    if q.get('preparation_revision') != draft['revision']:
        raise ValueError('预备导入已变化，请刷新后重试')
    if action == 'preparation_recheck':
        roots=q.get('dependency_roots') or [draft['state']['project'].get('game_root') or main['project'].get('game_root')]
        roots=[str(Path(p).resolve()) for p in roots if p]
        if not roots:raise ValueError('请先选择游戏本体依赖目录，再重新检查')
        if any(not Path(p).is_dir() for p in roots):raise ValueError('游戏本体依赖目录不存在')
        graphs={};resolved=0
        mounted={}
        for m in draft['state']['models']:
            if m.get('deleted'):continue
            recipe=m['source_recipe'];deps=list(dict.fromkeys(recipe.get('dependency_roots',[])+roots))
            key=(recipe['source_path'],tuple(deps))
            if key not in graphs:graphs[key]=SourceGraph(key[0],list(key[1]), index_path=source_index_path())
            mounted[m['source_uid']]=graphs[key]
            result=graphs[key].resolve({'entity':recipe['entity'],**({'mesh':m['source_mesh_override']} if m.get('source_mesh_override') else {})}, include_declarations=False, reference_only=True)
            old_status=m['source_inventory']['status'];recipe['dependency_roots']=deps
            for field in ('physical_id','mesh_file'):
                m['source_inventory'].pop(field,None)
            m['source_inventory'] = compact_inventory({
                **m['source_inventory'], 'status': result['status'], 'issues': result['unresolved'],
                'physical_files': result['files'],
            })
            if m['source_inventory'].get('attachments') and not m['source_inventory'].get('registration_group'):
                from source_components import assembly_key
                inv=m['source_inventory']
                inv.pop('model_key',None)
                if identity:=assembly_key(inv,graphs[key]):inv['model_key']=identity
            if result['status']=='resolved':
                resolved+=1
                if old_status!='resolved' and not m['source_inventory'].get('requires_attach_choice') and m.get('attach_import_mode') not in ('dependency','children'):m['import_selected']=True
            else:m['import_selected']=False
        for source in draft['state']['sources']:
            graph=mounted.get(source['source_uid'])
            if not graph:continue
            for node in source.get('components',[]):
                result=graph.resolve({'entity':node['entity']},include_declarations=False,reference_only=True)
                node.update(status=result['status'],issues=result['unresolved'])
        draft['state']['project']['game_root']=roots[0]
        catalog=draft.get('catalog') or {}
        if catalog.pop('physical_index',None):
            catalog.pop('physical_summary',None)
            catalog['physical_stale']=True
        draft['recheck_summary']={'resolved':resolved,'total':sum(not m.get('deleted') for m in draft['state']['models'])}
        return write(db,draft,q['preparation_revision'])
    if action == 'preparation_scan':
        if draft['state']['models'] or (draft.get('catalog') or {}).get('resources'):
            raise ValueError('请先合并或清空当前预备区，再扫描下一批')
        game_root=draft['state']['project'].get('game_root') or main['project'].get('game_root')
        query,source_root,base,dependency_issues=prepare_source(db,q,game_root,direct)
        query['country']=None
        query['reference_only']=True
        query['group_models']=True
        available_routes=effective_routes(draft['state'])
        catalog=scan(query,source_index_path(),draft['state']['project'],available_routes,dependency_issues,draft['state']['countries'])
        if not catalog['rows'] and not catalog['resources']['entries'] and not catalog.get('excluded_appearances'):
            if query.get('source_files'):
                shutil.rmtree(query['source_path'])
            raise ValueError('未找到模型，请检查来源 Mod 或 gfx 目录')
        draft['state']['project'].pop('batch_inputs',None)
        catalog['dependency_issues'] = dependency_issues
        catalog['staged_roots']=query.get('staged_roots',[])
        state = draft['state']
        from hio4_source_relinks import host_mod_name
        from hio4_tier_plan import catalog as tier_catalog
        source_mod = source_root.parent if source_root.name.lower()=='gfx' else source_root
        try:
            title = host_mod_name(source_mod)
        except (ValueError, OSError, RecursionError):
            title = None
        title = title or (Path(q['source_files'][0]).stem if q.get('source_files') else source_mod.name)
        catalog['project_name'] = str(title or 'Mod')[:100]
        # A host switch cannot change a catalog year. Prefer the mounted source,
        # then use a tier only if all installed profiles agree on its date.
        from hio4_host_profiles import PROFILES
        years={}
        for profile in PROFILES:
            for group in tier_catalog(profile).values():
                for tier in group['tiers']:
                    if tier.get('year'):years.setdefault(tier['equipment'],set()).add(tier['year'])
        source_uid = new_uid()
        state['sources'].append(dict(source_uid=source_uid,name=Path(query['source_path']).name,root_path=str(Path(query['source_path']).resolve())))
        from source_classification import register_tags
        # Resolve weak tag hints only after physical aliases have been grouped.
        # Distinct country wrappers of a common asset must not defeat deduplication.
        for item in catalog['rows']:
            evidence=item.get('classification',{})
            tag=evidence.get('entity_tag')
            if not tag or evidence.get('country'):continue
            aliases={a['entity'].partition('_')[0] for a in item.get('aliases',[])}
            if aliases-{tag}:continue
            if not evidence.get('scopes') and set(evidence.get('users',[]))<={tag}:
                evidence.update(country=tag,country_by='entity_tag')
        register_tags(state,{r['classification']['country'] for r in catalog['rows']
                             if r.get('classification',{}).get('country')})
        state['sources'][-1]['components']=catalog.get('components',[])
        from source_components import has_entry
        role_routes={}
        for r in available_routes:
            for key in r.get('reality_roles',[]):role_routes.setdefault(key,[]).append(r)
        known_tags = {c['source_tag'] for c in state['countries']}
        by_key, discovered = preparation_routes(effective_routes(state),state['project'])
        from special_scope import infer_origin,installed_origins
        # A Mod may redefine a vanilla entity. Only consult the host for the actual game source.
        origins=installed_origins(state) if source_root==base and not query.get('dependency_roots') else {}
        indexed={r['route_uid']:r for r in available_routes}
        for item in catalog['rows']:
            if item.get('component_only'):continue
            if item.get('entry_category')=='dependency' and not has_entry(item) and not item.get('attachments') and item['entity']!=q.get('game_entity') and not query.get('batch_entities'):
                continue
            tags = list(dict.fromkeys(m['country'] for m in item['memberships']
                                      if m.get('country') in known_tags))
            recipients={r.get('scope') for r in item.get('original_routes',[]) if r.get('scope')}
            # Only one unambiguous recipient may supply the legacy country suggestion.
            suggested=tags[0] if len(tags)==1 and len(recipients)<=1 else 'GEN'
            # A country wrapper establishes use, not ownership. Keep unconfirmed sources generic.
            source_tag='GEN' if item.get('original_routes') and not item.get('plugin_card') else suggested
            evidence_info=item.get('classification',{})
            if evidence_info:
                source_tag=evidence_info.get('country','GEN')
                users=evidence_info['users']
                if len(users)>1 or evidence_info.get('scopes'):suggested='GEN'
                elif users:suggested=users[0]
                elif not tags:suggested=source_tag
            confirmed=infer_origin(item,known_tags)
            if group:=item.get('registration_group'):
                suggested=group['country']
                confirmed=None
            if confirmed is not None and not evidence_info.get('country'):source_tag=suggested=confirmed
            if not item.get('plugin_card') and (scope:=origins.get(item['entity'])):
                source_tag=scope if scope in known_tags else 'GEN'
                if source_tag!='GEN':suggested=source_tag
                item['host_model_origin']=scope
            origin = next((c for c in state['countries'] if c['source_tag'] == source_tag), {})
            family_uid, model_uid, appearance_uid = new_uid(), new_uid(), new_uid()
            matches = routes_from_evidence(item['memberships'], by_key, discovered)
            if not matches and item.get('special_projects'):
                evidence=[p for p in item['special_projects'] if p.get('equipment') and 'context' not in p]
                inferred=[routes_from_evidence([dict(p,equipment=p.get('host_role') or p['equipment'])],
                                               by_key,discovered) for p in evidence]
                if inferred and len(inferred[0])==1 and all(group==inferred[0] for group in inferred):
                    matches=inferred[0]
            references=list(dict.fromkeys(r['archetype'] for r in matches))
            inferred_role=evidence_info.get('role')
            if inferred_role:
                selected=role_routes.get(inferred_role,[])
                compatible=[r for r in matches if inferred_role in r.get('reality_roles',[])]
                if matches and not compatible and not item.get('registration_group',{}).get('decision'):
                    from source_keys import shared_registration
                    structural_share=(evidence_info.get('role_by')=='source_key' and (
                        (inferred_role in ('apc','ifv') and set(references)<={'light_tank_chassis','modern_tank_chassis','mechanized_equipment'}) or
                        (inferred_role=='cavalry' and set(references)=={'infantry_equipment'})))
                    if structural_share or shared_registration(inferred_role,references):
                        evidence_info['shared_registration']=references
                    else:
                        evidence_info.setdefault('conflicts',{})['registration']=references
                matches=compatible or selected
            route = matches[0] if matches else {}
            pending_family=dict(family_uid=family_uid,country_uid=origin.get('country_uid',''),major_class=route.get('major_class','X'),subrange=route.get('subrange','pending'),name_en=item['entity'],name_zh='',numbering_member=False,sort_mode='auto')
            # Use only direct equipment references, never the model name, to suggest a year.
            dates=[int(e['year']) for e in item['memberships'] if e.get('kind')!='hio4.cards' and re.fullmatch(r'[12]\d{3}',str(e.get('year'))) and 1800<=int(e['year'])<=2200]
            if not dates:
                dates=[next(iter(years[e['equipment']])) for e in item['memberships'] if len(years.get(e.get('equipment'),()))==1]
            if dates:
                pending_family['first_service_year']=min(dates)
                item['suggested_year']=min(dates)
            item['paths']=sorted({x.get('kind','graphic_db.models') for x in item['memberships']})
            if item.get('registration_group') and not item['paths'] and evidence_info.get('sprite_link'):
                item['paths'].append('unit.sprite')
            if item.get('special_projects'):item['paths'].append('special_project')
            if item.get('entry_confirmation'):item['paths'].append('confirmed')
            if item.get('source_relinks') and any(r.get('kind')=='graphic_db.models' for r in item['source_relinks']) and not item['paths']:
                item['paths'].append('graphic_db.inherited')
            identified=bool(item['paths'] or q.get('game_entity') or q.get('source_files'))
            state['appearances'].append(dict(appearance_uid=appearance_uid,source_uid=source_uid,source_entity=item['entity'],name=item['entity']))
            state['models'].append(dict(model_uid=model_uid,family_uid="",pending_family=pending_family,appearance_uid=appearance_uid,
                source_uid=source_uid,source_entity=item['entity'],name_en=item['entity'],name_zh='',author='',
                is_base=True,numbering_member=False,enabled=False,recipient_tag=suggested,route_uid=route.get('route_uid',''),
                route_uids=[r['route_uid'] for r in matches],
                import_selected=bool(identified and item['default_selected']),
                attach_import_mode='whole' if item.get('attachments') else 'independent',
                source_recipe=dict(source_path=str(Path(query['source_path']).resolve()),dependency_roots=query.get('dependency_roots',[]),entity=item['entity']),
                source_inventory=compact_inventory(item)))
            model=state['models'][-1]
            if references:model['reference_game_positions']=references
            if evidence_info.get('candidates'):model['reality_candidates']=evidence_info['candidates']
            if inferred_role:model.update(reality_role=inferred_role,role_origin='local')
            if decision:=item.get('registration_group',{}).get('decision'):
                if decision in ('review','knowledge'):
                    model['role_origin']='ai_review'
                if decision=='provisional':
                    model['classification_record']=dict(tentative=True,method='appearance_provisional')
            apply_card(state['models'][-1],indexed.get(item.get('plugin_card',{}).get('route_uid')))
        from scan_inference import infer_batch,review_queue
        infer_batch(state,available_routes,main['models'],[*query['dependency_roots'],source_mod])
        from reality_knowledge import apply_confirmed
        catalog['knowledge_review']=apply_confirmed(state,[*query['dependency_roots'],source_root],scanned=catalog['rows'])
        fill_roles(state)
        infer_preparation_defaults(state)
        sync_bindings(state)
        catalog['host_unmapped_count']=sum(bool(m.get('host_unmapped')) for m in state['models'])
        catalog['classification_review']=list(review_queue(state['models']))
        catalog['named_position_candidates'] = scan_new_positions(catalog, query)
        draft['catalog'] = catalog_summary(catalog)
        if direct is not None:return draft
        return write(db,draft,q['preparation_revision'])
    if action == 'preparation_clear':
        removed=clear_owned_files(db,draft,main)
        for key in ('models','families','appearances','resources','attachments','icons','sources','deployments'):
            draft['state'][key] = []
        draft['catalog'] = None
        draft['state']['project'].pop('batch_inputs',None)
        draft['removed_staging']=removed
        return write(db,draft,q['preparation_revision'])
    if action == 'preparation_save':
        edited = q['state']
        if edited['project']['project_uid'] != main['project']['project_uid']:
            raise ValueError('项目身份不匹配')
        old = {m['model_uid']:m for m in draft['state']['models']}
        edited['sources']=copy.deepcopy(draft['state']['sources'])
        for model in edited['models']:
            if model['model_uid'] not in old:
                raise ValueError('预备型号须来自扫描结果')
            for field in ('source_recipe','source_inventory','source_uid','source_entity','appearance_uid'):
                model[field] = old[model['model_uid']][field]
            if 'classification_record' in old[model['model_uid']]:
                model['classification_record']=old[model['model_uid']]['classification_record']
            from scan_relations import check_choice
            check_choice(model,draft)
            model['enabled'] = False
            model['numbering_member'] = False
        edited['routes']=copy.deepcopy(main['routes'])
        refresh_profile(edited,main)
        if q.get('fill_missing_roles'):
            fill_roles(edited, missing_only=True)
        infer_preparation_defaults(edited)
        sync_bindings(edited)
        edited['families']=[]
        view=pending_view(edited,main)
        # Unmatched entries remain editable drafts without a formal family.
        incomplete={f['family_uid'] for f in view['families'] if not f.get('country_uid') or not f.get('major_class') or not f.get('subrange')}
        view['models']=[m for m in view['models'] if m['family_uid'] not in incomplete]
        view['families']=[f for f in view['families'] if f['family_uid'] not in incomplete]
        issues = validate(view,preparation=True)
        if issues:
            raise ValueError('\n'.join(issues))
        if draft.get('catalog') is not None:
            from scan_inference import review_queue
            draft['catalog']['host_unmapped_count']=sum(bool(m.get('host_unmapped')) for m in edited['models'])
            draft['catalog']['classification_review']=list(review_queue(edited['models']))
        draft['state'] = edited
        return write(db,draft,q['preparation_revision'])
    if action != 'preparation_merge':
        raise ValueError('未知预备区操作')
    if q['revision'] != main['project']['revision']:
        raise ValueError('主项目修订已变化，请刷新')
    prepared=pending_view(draft['state'],main)
    chosen = [m for m in prepared['models'] if m.get('import_selected') and not m.get('deleted')]
    chosen.sort(key=lambda m:not m.get('is_base'))
    chosen_ids={m['model_uid'] for m in chosen}
    for m in chosen:
        if not can_classify(m) and not (q.get('keep_position',True) and can_bind(m)):
            if m.get('target_family_uid') or not m.get('is_base'):
                # Never put an existing family into X because one new variant lacks a position.
                family=copy.deepcopy(m['pending_family'])
                family['family_uid']=new_uid()
                prepared['families'].append(family)
                m['pending_unclassified']=True
                m.update(is_base=True,family_uid=family['family_uid'])
            continue
        if not m.get('is_base') and not m.get('variant_suffix','').strip():raise ValueError(m['name_en']+': 请填写改型后缀')
        if m.get('family_mode')=='existing' and not m.get('target_family_uid'):raise ValueError(m['name_en']+': 请选择已有家族')
        if m.get('target_family_uid') and not any(f['family_uid']==m['target_family_uid'] and not f.get('deleted') for f in main['families']):
            base=next((b for b in prepared['models'] if b.get('is_base') and b['family_uid']==m['family_uid'] and not b.get('deleted')),None)
            if not base or base['model_uid'] not in chosen_ids:raise ValueError(m['name_en']+': 请同时选择本批家族的基础型号合并')
        f=next(f for f in prepared['families'] if f['family_uid']==m['family_uid'])
        if m.get('reality_candidates') and not m.get('reality_role') and not m.get('routes_unlocked'):
            m['pending_unclassified']=True
            continue
        if not f.get('country_uid'):
            raise ValueError(m['name_en']+': 请先确认来源国')
    if not chosen:
        raise ValueError('请选择至少一个完整型号')
    next_state = copy.deepcopy(main)
    if incoming is not None and direct is None:
        from hio4_host_profiles import carry_roles
        carry_roles(incoming['project'],next_state['project'],chosen)
    from source_classification import register_tags
    source_tags={c['country_uid']:c['source_tag'] for c in prepared['countries']}
    used={f['country_uid'] for f in prepared['families'] if f.get('country_uid') in source_tags}
    register_tags(next_state,{source_tags[uid] for uid in used})
    from registration_groups import active_group
    register_tags(next_state,{tag for m in chosen if (group:=active_group(m)) for tag in group['users']})
    dest_tags={c['source_tag']:c['country_uid'] for c in next_state['countries']}
    for family in prepared['families']:
        if family.get('country_uid') in used:
            family['country_uid']=dest_tags[source_tags[family['country_uid']]]
    graphs = {}
    icon_registrar = DesignerIconRegistrar(next_state, new_uid)
    icons_bound = 0
    countries={f['family_uid']:f['country_uid'] for f in main['families'] if not f.get('deleted')}
    seen={import_identity(m,countries[m['family_uid']],bool(m.get('route_uid'))) for m in main['models']
          if m.get('family_uid') in countries}
    for original in chosen:
        m = copy.deepcopy(original)
        from original_routes import import_rules
        original_rules=import_rules(m)
        if original_rules:
            for rule in original_rules:rule['id']=new_uid()
            m['cross_rules']=original_rules
        card=m.get('source_inventory',{}).get('plugin_card')
        keep=q.get('keep_position',True) and can_bind(m)
        if not m.get('name_en','').strip() or (direct is None and keep and not card and not m.get('author','').strip()):
            raise ValueError(m['source_entity']+': 请填写英文名称与作者')
        family = copy.deepcopy(next(f for f in prepared['families'] if f['family_uid']==m['family_uid']))
        identity=import_identity(m,family['country_uid'],keep)
        if identity and identity in seen:continue
        bindings = model_bindings(m) if keep else []
        recipe = m['source_recipe']
        key = json.dumps([recipe['source_path'],recipe['dependency_roots']])
        graph = graphs.setdefault(key, None)
        if graph is None:
            graph = graphs[key] = SourceGraph(recipe['source_path'], recipe['dependency_roots'], index_path=source_index_path())
        check = graph.resolve({'entity':recipe['entity'],**({'mesh':m['source_mesh_override']} if m.get('source_mesh_override') else {})}, reference_only=True)
        if check['status']!='resolved':
            if direct is not None:
                direct['blocked'].append(dict(entity=m['source_entity'],reason=' · '.join(check['unresolved'])))
                continue
            raise ValueError(m['source_entity']+': '+'; '.join(check['unresolved']))
        seen.add(identity)
        route = next((r for r in next_state['routes'] if r['route_uid']==bindings[0].get('route_uid')), None) if keep else None
        if keep and not route:
            raise ValueError('主项目缺少目标装备定位：'+bindings[0]['route'])
        family['numbering_member'] = True
        family['major_class'] = (m.get('major_class') or family['major_class']) if not m.get('target_family_uid') else family['major_class']
        family['subrange'] = (m.get('subrange') or family['subrange']) if not m.get('target_family_uid') else family['subrange']
        if keep:
            m.update(enabled=True,numbering_member=True,route_uid=route['route_uid'],source_route_role=binding_spec(bindings[0])[3])
            if not m.get('target_family_uid'):
                # Independent registration IDs do not consume another legacy family number when a segment is full.
                from hio4_numbering import ranges
                major,sub=family['major_class'],family['subrange']
                lo,hi=ranges(next_state).get(major,{}).get(sub,(0,-1))
                peers=[f for f in next_state['families'] if not f.get('deleted') and f.get('numbering_member',True)
                       and (f['country_uid'],f['major_class'],f['subrange'])==(family['country_uid'],major,sub)]
                if peers:family['sort_mode']=peers[0].get('sort_mode','auto')
                if len(peers)>=(hi-lo+1)//10:
                    family['numbering_member']=m['numbering_member']=False
        else:
            for obj in (m,family):
                for field in ('route_uid','route_uids','source_route_role','preferred_default'):
                    obj.pop(field,None)
                obj['numbering_member']=False
                if not can_classify(m):obj.update(major_class='X',subrange='pending')
            if can_classify(m):
                family['reality_role']=m['reality_role']
                if not q.get('keep_position',True):m['mapping_disabled']=True
            m.update(enabled=False,equipment_bindings=[],routes_unlocked=True)
            m.pop('pending_unclassified',None)
        m['symbol_slug'] = __import__('re').sub(r'[^A-Za-z0-9_]+','_',m['name_en']).strip('_')
        if direct is not None and not m['symbol_slug']:
            m['symbol_slug']='Model'
        if not m['symbol_slug']:
            raise ValueError('英文名称需要至少一个英文字母或数字')
        if not m['symbol_slug'][0].isalpha():m['symbol_slug']='M_'+m['symbol_slug']
        m.pop('import_selected',None)
        m.pop('pending_family',None)
        m.pop('target_family_uid',None)
        m.pop('family_mode',None)
        for collection, record in [('families',family),('sources',next(x for x in draft['state']['sources'] if x['source_uid']==m['source_uid'])),('appearances',next(x for x in draft['state']['appearances'] if x['appearance_uid']==m['appearance_uid']))]:
            if not any(x[IDS[collection]]==record[IDS[collection]] for x in next_state[collection]):
                next_state[collection].append(copy.deepcopy(record))
        next_state['models'].append(m)
        c = next(c for c in next_state['countries'] if c['country_uid'] == family['country_uid'])
        game_tag = m.get('recipient_tag') or c.get('game_tag') or c['source_tag']
        auto_group=active_group(original)
        if auto_group and game_tag==auto_group['country']:
            game_tag=c.get('game_tag') or c['source_tag']
            m['recipient_tag']=game_tag
        deployment=dict(binding_uid=new_uid(),model_uid=m['model_uid'],game_tag=game_tag,enabled=keep)
        if original_rules:deployment['cross']={'enabled':False}
        next_state['deployments'].append(deployment)
        if auto_group:
            for tag in sorted(set(auto_group['users'])-{game_tag}):
                next_state['deployments'].append(dict(binding_uid=new_uid(),model_uid=m['model_uid'],
                    game_tag=tag,enabled=True,from_registration=True))
        from scan_relations import selected_icon
        chosen_icon=selected_icon(m)
        if auto_group and 'manual_icon' not in m:
            from registration_groups import bind_icons
            from hio4_host_profiles import host
            count=bind_icons(m,family,graph,icon_registrar,host(next_state['project']))
            icons_bound+=count
            if count:continue
        if chosen_icon is not None and not chosen_icon.get('icon_path'):continue
        if chosen_icon:
            from hio4_source_icons import generic_game_icon, resolve_designer_icon
            resolved=resolve_designer_icon(graph,chosen_icon['icon_path'])
            if 'manual_icon' not in m and generic_game_icon(graph,resolved):continue
            role=route['archetype'] if keep else (card or {}).get('archetype') or next((e['equipment'] for e in m['source_inventory']['memberships'] if e.get('equipment')),'pending')
            if not icon_registrar.bind(m,family,game_tag,role,(resolved,chosen_icon)):
                raise ValueError('图标绑定失败 '+chosen_icon['icon_path'])
            icon=next_state['icons'][-1]
            if chosen_icon['icon'].casefold()==icon['relative_path'].casefold():icon['relative_path']=chosen_icon['icon']
            if card and keep and card['host']==next_state['project'].get('model_import',{}).get('host_kind','vanilla') and route['archetype']==card['archetype']:icon['equipment']=card['equipment']
            icons_bound+=1
            continue
        if m.get('source_mesh_override'):
            continue
        for binding in bindings:
            candidate = select_designer_icon(graph, m['source_inventory']['memberships'], binding['route'], c['source_tag'], binding.get('template'))
            if icon_registrar.bind(m, family, game_tag, binding_spec(binding)[0], candidate):
                icons_bound += 1
    # Save is revision-checked and validates the complete combined project before mutation.
    label='批量导入' if direct is not None else ('跨项目导入型号' if incoming is not None else '合并预备导入')
    saved=main if len(next_state['models'])==len(main['models']) else save(db,next_state,label,q['revision'])
    if direct is not None:
        direct['committed']=saved is not main
        return saved
    if incoming is not None:
        return dict(merged=len(saved['models'])-len(main['models']),icons_bound=icons_bound)
    ids = {m['model_uid'] for m in chosen}
    draft['state']['models'] = [m for m in draft['state']['models'] if m['model_uid'] not in ids]
    remaining_families = {m['family_uid'] for m in draft['state']['models']}
    draft['state']['families'] = [f for f in draft['state']['families'] if f['family_uid'] in remaining_families]
    added=len(saved['models'])-len(main['models'])
    return dict(merged=added,duplicates=len(chosen)-added, icons_bound=icons_bound, preparation=write(db,draft,q['preparation_revision']))
