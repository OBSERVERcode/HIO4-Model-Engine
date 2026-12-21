"""Entry-led, evidence-preserving inventory. Classification is not runtime proof."""
import re
from collections import Counter, defaultdict
from pathlib import Path
from hio4_source_graph import SourceGraph
from hio4_source_scan import parse, scalar, walk
from hio4_source_entries import script_model_entries
from hio4_source_relinks import fingerprint, host_mod_name, source_links


def apply_attach_policy(rows, edges, explicit=None):
    """Keep effective attachment edges separate from clone provenance."""
    outgoing_by_entity, incoming_by_entity = defaultdict(list), defaultdict(list)
    for edge in edges:
        if edge['kind'] == 'attach':
            outgoing_by_entity[edge['source']].append(edge)
            incoming_by_entity[edge['target']].append(edge)
    for row in rows:
        outgoing = outgoing_by_entity.get(row['entity'], [])
        incoming = incoming_by_entity.get(row['entity'], [])
        row.setdefault('entry_category', row['category'])
        row['attachments'] = outgoing
        row['attached_to'] = incoming
        row['requires_attach_choice'] = False
        row['category'] = 'independent_entry'
        row['default_selected'] = row['status']=='resolved'
    from source_components import organize
    organize(rows, explicit)


def model_pool_icons(nodes):
    """A single Entity and a single icon in the same unfiltered pool are evidence."""
    result = {}
    weighted = defaultdict(lambda: ([],set(),set()))
    for pool in walk(nodes):
        if pool['key'] != 'pool' or not isinstance(pool['value'], list):
            continue
        data = pool['value']
        # A repeated weight or resource list cannot identify a unique split-pool partner.
        if any(n>1 for n in Counter(node['key'] for node in data).values()):
            continue
        if any(node['key'] in ('limit', 'sub_units', 'ideologies', 'cultures') and node['value'] for node in data):
            continue
        models = [node for node in data if node['key'] == 'models' and isinstance(node['value'], list)]
        icons = {row['value'] for node in data if node['key'] == 'icons' and isinstance(node['value'], list)
                 for row in node['value'] if row['key'] is None and isinstance(row['value'], str)}
        targets = {row['value'] for node in models for row in node['value']
                   if row['key'] is None and isinstance(row['value'], str)}
        # Pair split pools only for a unique weight within this equipment and country.
        for weight in [scalar(data,'weight')]:
            if any(node['key'] in ('icons_weight','models_weight') for node in data):continue
            if not weight or not re.fullmatch(r'[+-]?\d+(?:\.\d+)?',weight): continue
            from decimal import Decimal
            refs,entities,images=weighted[Decimal(weight)]
            refs.extend(models)
            entities.update(targets)
            images.update(icons)
        if len(icons) == len(targets) == 1:
            result.update((id(node), next(iter(icons))) for node in models)
    for refs,entities,images in weighted.values():
        if len(entities)==len(images)==1:
            for node in refs:result.setdefault(id(node),next(iter(images)))
    return result


def inherited_pool_links(graph, entities, errors):
    """Record lower-layer registrations for selected appearances without widening import discovery."""
    links = defaultdict(list)
    rank = len(graph.roots) - 1
    for info in graph.files.values():
        relative = info['relative']
        if info['layer'] >= rank or '/graphic_db/' not in relative.lower() or not relative.lower().endswith('.txt'):
            continue
        root = Path(info.get('content_package') or graph.roots[info['layer']])
        try:
            text = Path(info['path']).read_text('utf-8-sig')
            file_hash = fingerprint(text)
            for scope in parse(text):
                if not isinstance(scope['value'], list):
                    continue
                for equipment in scope['value']:
                    if not isinstance(equipment['value'], list):
                        continue
                    for node in walk(equipment['value']):
                        if node['key'] != 'models' or not isinstance(node['value'], list):
                            continue
                        for atom in node['value']:
                            name = atom['value']
                            if atom['key'] is not None or not isinstance(name, str) or name not in entities:
                                continue
                            if info.get('alternatives'):
                                errors.append(dict(file=relative, entity=name, error='多个 DLC 提供同路径模型池，未选定覆盖来源'))
                                continue
                            links[name].append(dict(kind='graphic_db.models', file=relative, line=atom['line'],
                                                    token=name, country=scope['key'], file_sha256=file_hash,
                                                    source_root=str(root)))
        except (OSError, ValueError, RecursionError) as exc:
            errors.append(dict(file=relative, error=str(exc)))
    return links


def shared_dependency_definition(definitions, evidence, pools):
    """Find a single DLC Entity used by both a host design and the DLC's own pool."""
    if len(definitions) != 1:
        return None
    definition = definitions[0]
    package = definition.get('content_package')
    if not package or definition.get('alternatives'):
        return None
    designs = [item for item in evidence if item.get('kind') == 'create_equipment_variant.model']
    if not designs or any(not item.get('country') for item in designs):
        return None
    countries = {item['country'] for item in designs}
    if not countries.issubset({pool['country'] for pool in pools if pool['source_root'] == package}):
        return None
    return definition


def catalog_source(q, *, index_path=None, graph=None):
    graph = graph or SourceGraph(q['source_path'], q.get('dependency_roots', []), index_path=index_path)
    rank = len(graph.roots) - 1
    country = q.get('country')
    memberships, invalid, errors = defaultdict(list), [], []
    if q.get('trace_relationships'):
        from special_sources import SpecialSources
        graph.special_sources=SpecialSources(rank)
    try:
        host_mod = host_mod_name(graph.roots[-1])
    except (OSError, ValueError, RecursionError) as exc:
        errors.append(dict(file='descriptor.mod', error=str(exc)))
        host_mod = None
    # Country is taken from the parsed wrapper, never inferred from model spelling.
    for info in sorted((f for f in graph.files.values() if '/graphic_db/' in f['relative'].lower()
                        and f['relative'].lower().endswith('.txt')),key=lambda f:f['relative'].casefold()):
        inherited=info['layer']!=rank
        if inherited and (not q.get('trace_relationships') or not graph.primary_entities):
            continue
        try:
            text = Path(info['path']).read_text('utf-8-sig')
            file_hash = fingerprint(text)
            for c in parse(text):
                if not isinstance(c['value'], list) or (country and c['key'] != country):
                    continue
                for equipment in c['value']:
                    if not isinstance(equipment['value'], list):
                        continue
                    paired_icons = model_pool_icons(equipment['value'])
                    if q.get('trace_relationships'):
                        from original_routes import pool_evidence
                        original = pool_evidence(equipment['value'])
                        if not info.get('alternatives'):
                            graph.special_sources.pool(c['key'],equipment,info)
                    for node in walk(equipment['value']):
                        if node['key'] != 'models' or not isinstance(node['value'], list):
                            continue
                        for atom in node['value']:
                            evidence = dict(country=c['key'], equipment=equipment['key'], file=info['relative'],
                                            layer=info['layer'], inherited=inherited,line=atom['line'])
                            name = atom['value']
                            if inherited and (not isinstance(name,str) or name not in graph.primary_entities):
                                continue
                            if info.get('alternatives'):
                                errors.append(dict(file=info['relative'],entity=name,error='多个 DLC 提供同路径，未选择模型池'))
                                continue
                            if atom['key'] is not None or not isinstance(name, str):
                                invalid.append(dict(evidence, value=name)); continue
                            # Missing entity definitions remain blocked entries. Malformed tokens are separate.
                            if ('entity', name) not in graph.index and not name.endswith('_entity'):
                                invalid.append(dict(evidence, value=name)); continue
                            if icon := paired_icons.get(id(node)):
                                evidence['icon'] = icon
                            if q.get('trace_relationships') and id(node) in original:
                                evidence['pool'] = original[id(node)]
                                if evidence['pool'].get('paired'):
                                    evidence['icon'] = evidence['pool']['icons'][0]
                                elif evidence['pool'].get('unsupported') or 'sequence' in evidence['pool']:
                                    evidence.pop('icon',None)
                                elif evidence.get('icon'):
                                    evidence['weight_hint'] = True
                            if not inherited:
                                evidence['site'] = dict(line=atom['line'], token=name, file_sha256=file_hash)
                            memberships[name].append(evidence)
        except (ValueError, UnicodeError) as exc:
            errors.append(dict(file=info['path'], error=str(exc)))
    additional, script_errors = script_model_entries(graph, country,trace=q.get('trace_relationships',False))
    errors.extend(script_errors)
    for name, evidence in additional.items():
        memberships[name].extend(evidence)
    if q.get('trace_relationships'):
        from scan_relations import collect
        collect(graph,memberships,errors,country,q.get('game_entity'))
    dependency_links = inherited_pool_links(graph, graph.primary_entities | set(memberships), errors) if host_mod else {}
    roots = set(memberships)
    confirmations = list(q.get('confirmed_entries', []))
    registry = Path(__file__).with_name('source_entry_confirmations.json')
    if registry.is_file():
        for record in __import__('json').loads(registry.read_text('utf-8')):
            if Path(record['source_path']).resolve()==Path(q['source_path']).resolve() and (not country or record['country']==country):
                confirmations.append(record)
    confirmed = {record['entity']: record for record in confirmations}
    roots.update(confirmed)
    # Name/file country markers scope inventory only; they do NOT establish gameplay routes.
    marker = re.compile(r'(^|_)' + re.escape(country) + r'(_|\.|$)', re.I) if country else None
    scoped = {name for name in graph.primary_entities if not marker or marker.search(name) or any(
        marker.search(Path(d['relative']).name) for d in graph.index['entity', name] if d['layer'] == rank)}
    if q.get('game_entity'):
        chosen = q['game_entity']
        if chosen not in graph.primary_entities:
            raise ValueError('本机来源中没有可解析的指定实体 ' + chosen)
        scoped = roots = {chosen}
    edges, visited = [], set()
    def visit(name):
        if name in visited:
            return
        visited.add(name)
        try:
            raw = graph.definition('entity', name)
            effective = graph.effective_view('entity', name)
            parent = scalar(raw['node']['value'], 'clone')
            refs = []
            if parent:
                refs.append(dict(target=parent, kind='clone', slot=None, node=None))
            for n in walk(effective['nodes']):
                if (n['key'] or '').lower() == 'attach' and isinstance(n['value'], list):
                    for a in n['value']:
                        if (a['key'] or '').lower() != 'name' and isinstance(a['value'], str):
                            refs.append(dict(target=a['value'], kind='attach', slot=scalar(n['value'], 'name'), node=a['key']))
            for ref in refs:
                edges.append(dict(ref, source=name, file=raw['relative']))
                visit(ref['target'])
        except ValueError as exc:
            errors.append(dict(entity=name, error=str(exc)))
    for name in sorted(scoped | roots):
        visit(name)
    incoming = defaultdict(list)
    for edge in edges:
        incoming[edge['target']].append(edge)
    rows = []
    for name in sorted(visited):
        uses = incoming[name]
        category = 'independent_entry' if name in roots else 'dependency' if uses else 'unassociated_appearance'
        result = graph.resolve({'entity': name}, include_declarations=False, reference_only=q.get('reference_only',False))
        try:
            d = graph.effective_view('entity', name)
            mesh = scalar(d['nodes'], 'pdxmesh')
            source = dict(file=d['relative'], line=d['node']['line'], layer=d['layer'])
        except ValueError:
            mesh, source = None, None
        evidence = memberships[name]
        links = []
        if host_mod:
            definitions = graph.index.get(('entity', name), [])
            source_definitions = [item for item in definitions if item['layer'] == rank]
            definition = source_definitions[0] if len(source_definitions) == 1 else None
            if definition is not None and Path(definition['path']) != graph.roots[-1] / definition['relative']:
                definition = None
            links = source_links(evidence, definition, name)
            pools = dependency_links.get(name, ())
            links.extend(pools)
            if inherited := shared_dependency_definition(definitions, evidence, pools):
                alias, = source_links([], inherited, name)
                links.append(dict(alias, source_root=inherited['content_package']))
        for item in evidence:
            item.pop('site', None)
        rows.append(dict(entity=name, category=category, memberships=evidence, used_by=uses,
                         source_relinks=links, source_host_mod=host_mod if links else None,
                         entry_confirmation=confirmed.get(name),
                         source=source, pdxmesh=mesh, status=result['status'], issues=result['unresolved'],
                         physical_files=result['files'], runtime_dependencies=result['runtime_dependencies'],
                         default_selected=name in roots,
                         can_select_independently=result['status'] == 'resolved',
                         promotion_requires=['target_route', 'model_identity'],
                         same_name_lower_layer=any(d['layer'] < rank for d in graph.index.get(('entity', name), [])),
                         attachment_compatibility='original_owner_and_slot_only_until_verified'))
    apply_attach_policy(rows, edges, q.get('game_entity'))
    requested = set(q.get('selected_entities', [r['entity'] for r in rows if r['default_selected']]))
    by_name = {r['entity']: r for r in rows}
    selection_errors = [{'entity': n, 'error': 'unknown entity' if n not in by_name else 'resources blocked'}
                        for n in sorted(requested) if n not in by_name or by_name[n]['status'] != 'resolved']
    return dict(schema='hio4.source-catalog.v2', source=q['source_path'], country=country,
                script_shadowed=getattr(graph,'script_shadowed',[]),
                import_policy='effective_attach_assemblies',
                entry_scope='source graphic_db and static model references; runtime conditions are not evaluated',
                counts=dict(Counter(r['category'] for r in rows)),
                status_counts=dict(Counter(r['status'] for r in rows)),
                membership_count=sum(map(len, memberships.values())), rows=rows, edges=edges,
                invalid_tokens=invalid, diagnostics=errors, parse_errors=graph.errors,
                mounted_content=graph.mounted_content,resolution_notes=graph.resolution_notes,
                index_cache={'hits': graph.index_cache_hits, 'misses': graph.index_cache_misses},
                declaration_workers=graph.declaration_workers,
                selected_entries=[{'entity': n} for n in sorted(requested) if n in by_name and by_name[n]['status']=='resolved'],
                selection_errors=selection_errors,
                limitations=['script and history entries are static evidence; dynamic model arguments and unresolved types require confirmation',
                             'country-marker scope is inventory evidence, not country ownership',
                             'clone parents retained as provenance; overridden parent attachments may be historical dependencies',
                             'resolved means resource closure only, not supported gameplay route or in-game validation'])
