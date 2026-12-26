"""Physical resource inventory and effective reference edges for one batch mount."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import struct

from hio4_asset_resources import IMAGE_TYPES, TEXTURE_FIELDS, mesh_images, overridden_images
from hio4_source_graph import file_digest, file_stamp, read_declarations, game_resource_path
from hio4_source_scan import attachment_edges, parse, scalar, walk

SUFFIXES = tuple(IMAGE_TYPES | {'.mesh', '.anim'})
INVALID = (ValueError, IndexError, struct.error, OSError, RecursionError)
INCOMPLETE = INVALID + (KeyError,)


def digest(data):
    return sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def layer_info(root):
    path = (root.parent if root.name.lower() == 'gfx' else root) / 'descriptor.mod'
    try:
        fields = parse(path.read_text('utf-8-sig'))
    except (OSError, ValueError, RecursionError):
        fields = []
    return dict(root=str(root), name=scalar(fields, 'name') or root.name, author=scalar(fields, 'author'))


def record(info):
    result = dict(path=info['relative'], layer=info['layer'])
    if 'content_package' in info:
        result['package'] = info['content_package']
    try:
        result['sha256'] = file_digest(*file_stamp(info['path'])).hex()
    except OSError as exc:
        result['issue'] = str(exc)
    return result


def site(item, status):
    return dict(kind=item['kind'], name=item['name'], file=item['relative'],
                line=item['node']['line'], layer=item['layer'], status=status)


class PhysicalIndex:
    def __init__(self, graph, *, baseline=False, discover_combinations=False):
        self.discover_combinations = discover_combinations
        self.graph = graph
        self.rank = len(graph.roots) - 1
        self.files = {}
        self.meshes = {}
        self.inherited = set()
        self.direct = set()
        self.references = {}
        self.dependency_edges = []
        self.issues = []
        self.layers = [layer_info(root) for root in graph.roots]
        counts = [Counter() for _ in graph.roots]
        for key, info in graph.files.items():
            if not key.endswith(SUFFIXES):
                continue
            counts[info['layer']][key.rsplit('.', 1)[-1]] += 1
            # Avoid embedding unrelated game UI in every project.
            if (not baseline and info['layer'] == self.rank) or key.endswith(('.mesh', '.anim')):
                self.add(info)
        for layer, count in zip(self.layers, counts):
            layer['mounted'] = dict(count)
        for key, prior in graph.overrides.items():
            if key.endswith(SUFFIXES):
                entry = self.add(graph.files[key]) if key in graph.files else self.files.setdefault(
                    key, dict(path=prior[-1][0]['relative'], masked=True))
                entry['overrides'] = [dict(record(info), reason=reason) for info, reason in prior]
            elif key.endswith(('.asset', '.gfx')):
                for info, reason in prior:
                    declarations, error = read_declarations(Path(info['path']))
                    if error:
                        self.issues.append(error)
                    for kind, name, node in declarations:
                        if kind in ('pdxmesh', 'animation', 'spritetype'):
                            self.declare(dict(info, kind=kind, name=name, node=node), 'masked')
        for (kind, name), records in graph.index.items():
            if baseline and kind != 'pdxmesh':
                continue
            if kind not in ('pdxmesh', 'animation', 'spritetype'):
                continue
            try:
                active = graph.effective_view(kind, name)
            except INVALID:
                active = None
            for item in records:
                if active and item['node'] is active['node']:
                    continue
                self.declare(item, 'shadowed' if active else 'candidate')
            if active:
                self.declare(active, 'active')
        self.find_inherited()

    def add(self, info):
        key = info['relative'].lower()
        if key not in self.files:
            row = self.files[key] = record(info)
            if info.get('alternatives'):
                row['alternatives'] = [record(dict(info, path=p, content_package=p))
                                       for p in info['alternatives']]
                if any(a.get('sha256') != row.get('sha256') for a in row['alternatives']):
                    row['ambiguous'] = True
        return self.files[key]

    def declare(self, item, status):
        kind, name = item['kind'], item['name']
        nodes = item.get('nodes', item['node']['value'])
        raw = scalar(nodes, 'texturefile' if kind == 'spritetype' else 'file')
        if not raw:
            return
        try:
            info = self.graph.file(raw, item['relative'])
        except INVALID as exc:
            if item['layer'] == self.rank and kind != 'spritetype':
                self.issues.append(dict(site(item, status), error=str(exc), path=raw))
            return
        key = info['relative'].lower()
        if kind == 'spritetype' and key not in self.files and item['layer'] != self.rank:
            return
        entry = self.add(info)
        ref = site(item, status)
        entry.setdefault('declarations', []).append(ref)
        if status != 'active' or kind != 'pdxmesh':
            return
        mesh = self.meshes[name] = dict(file=key, declaration=ref, materials=[], animations=[])
        try:
            self.materials(mesh, info, nodes)
            for node in walk(nodes):
                if (node['key'] or '').lower() == 'animation' and isinstance(node['value'], list):
                    symbol = scalar(node['value'], 'type')
                    if symbol:
                        anim = self.graph.effective_view('animation', symbol)
                        path = scalar(anim['nodes'], 'file')
                        if path:
                            resource = self.add(self.graph.file(path, anim['relative']))
                            mesh['animations'].append(resource['path'].lower())
        except INVALID as exc:
            mesh['issue'] = str(exc)

    def materials(self, mesh, info, nodes):
        images, slots = mesh_images(*file_stamp(info['path']))
        settings = [n['value'] for n in nodes if (n['key'] or '').lower() == 'meshsettings'
                    and isinstance(n['value'], list)]
        skip = overridden_images(slots, settings)
        bindings = [(slot, ch, raw, 'embedded') for slot, ch, raw in images if (slot, ch) not in skip]
        for setting in settings:
            name, index = scalar(setting, 'name'), scalar(setting, 'index')
            targets = [s for s in slots if (not name or name == s[0]) and
                       (index is None or index.isdecimal() and int(index) == s[1])]
            for node in setting:
                channel = (node['key'] or '').lower()
                if channel in TEXTURE_FIELDS and isinstance(node['value'], str):
                    if len(targets) != 1:
                        mesh['uncertain_slots'] = True
                    bindings.append((targets[0] if len(targets) == 1 else (name, index),
                                     channel, node['value'], 'meshsettings'))
        for slot, channel, raw, origin in bindings:
            mat = dict(slot=slot, channel=channel, origin=origin, raw=raw)
            mesh['materials'].append(mat)
            try:
                mat['file'] = self.add(self.graph.file(raw, info['relative']))['path'].lower()
                relative, _ = game_resource_path(raw)
                if '/' not in relative and mat['file'] not in (
                        relative.lower(), (Path(info['relative']).parent / relative).as_posix().lower()):
                    mat['basename_fallback'] = True
                    if mesh.get('declaration'):
                        self.files[mat['file']].setdefault('candidates', []).append(mesh['declaration']['name'])
            except INVALID as exc:
                mat['issue'] = mesh['issue'] = str(exc)

    def mesh(self, symbol):
        if symbol in self.meshes:
            return self.meshes[symbol]
        if symbol:
            try:
                note = self.graph.definition('pdxmesh', symbol).get('reference_repair')
                if note:
                    return self.meshes.get(note['declared'])
            except INVALID:
                pass

    def find_inherited(self):
        """A replacement-only mod may have no entity declarations of its own."""
        if not self.rank:
            return
        touched, primary = set(), set()
        for name, mesh in self.meshes.items():
            files = [mesh['file'], *mesh['animations'],
                     *(m.get('file') for m in mesh['materials'] if not m.get('basename_fallback'))]
            if (mesh['declaration']['layer'] == self.rank or
                    any(self.files[k]['layer'] == self.rank for k in files if k)):
                touched.add(name)
                if (mesh['declaration']['layer'] == self.rank or self.files[mesh['file']]['layer'] == self.rank
                        or any(m.get('file') and not m.get('basename_fallback') and (self.discover_combinations or m['channel']=='texture_diffuse')
                               and self.files[m['file']]['layer']==self.rank for m in mesh['materials'])):
                    primary.add(name)
        owners = defaultdict(list)
        for kind, name in self.graph.index:
            if kind != 'entity' or name in self.graph.primary_entities:
                continue
            try:
                source = self.graph.effective_view('entity', name)
                nodes = source['nodes']
            except INVALID:
                continue
            mesh = self.mesh(scalar(nodes, 'pdxmesh'))
            if mesh and mesh['declaration']['name'] in touched:
                self.inherited.add(name)
                if mesh['declaration']['name'] in primary:
                    self.direct.add(name)
            for n in walk(nodes):
                if (n['key'] or '').lower() == 'attach' and isinstance(n['value'], list):
                    for slot, joint, target in attachment_edges(n['value']):
                        owners[target].append(dict(source=name, target=target, slot=slot, node=joint,
                            kind='attach', file=source['relative'], layer=source['layer'], line=source['node']['line']))
        # An original unit may attach a standard soldier replaced by this mod.
        # Keep the reverse socket site without importing every vanilla army.
        for target in sorted(self.graph.primary_entities):
            self.dependency_edges.extend(owners[target])
        if self.discover_combinations:
            # A changed attachment can be the sole contribution of a Mod.
            # Walk upward to registered parents, not down to unrelated units.
            pending = list(self.direct | self.graph.primary_entities)
            visited = set(pending)
            while pending:
                for owner in owners[pending.pop()]:
                    name = owner['source']
                    if name not in visited:
                        visited.add(name)
                        self.inherited.add(name)
                        self.direct.add(name)
                        pending.append(name)
        pending = list(self.inherited)
        while pending:
            for owner in owners[pending.pop()]:
                self.dependency_edges.append(owner)
                name = owner['source']
                if name not in self.inherited:
                    self.inherited.add(name)
                    pending.append(name)
        self.graph.primary_entities.update(self.inherited)
        self.graph.physical_scan = self

    def separate(self, memberships):
        """Keep extra dependency sites out of existing route indices and import keys."""
        extra = {}
        for name in sorted(self.inherited):
            links = memberships.get(name, [])
            original = [e for e in links if not e.get('inherited') and e.get('kind') not in
                        ('unit.sprite', 'equipment.visual_level')]
            if name in self.direct and links and not original:
                continue
            self.graph.primary_entities.discard(name)
            if original:
                memberships[name] = original
            else:
                memberships.pop(name, None)
            additional = [e for e in links if e not in original]
            source = self.graph.effective_view('entity', name)
            self.references[name] = dict(source=site(source, 'active'), memberships=additional,
                                         pdxmesh=scalar(source['nodes'], 'pdxmesh'))
            if additional:
                extra[name] = additional
        return extra

    def fingerprint(self, name, rows, stack=()):
        if name in stack:
            raise ValueError('attach cycle')
        row = rows[name]
        if row.get('physical_id'):
            return row['physical_id']
        if row['status'] != 'resolved':
            raise ValueError('incomplete entity')
        graph = self.graph

        def signature(nodes, context, kind, root=True):
            parts = []
            for n in nodes:
                key, op, value = n['key'], n['op'], n['value']
                field = (key or '').lower()
                if root and field in ('name', 'clone'):
                    continue
                if isinstance(value, list):
                    value = signature(value, context, field, False)
                elif kind == 'attach' and key and field != 'name':
                    value = self.fingerprint(value, rows, (*stack, name))
                elif field == 'pdxmesh':
                    value = self.mesh_identity(value, signature)
                elif kind == 'animation' and field == 'type':
                    animation = graph.effective_view('animation', value)
                    value = signature(animation['nodes'], animation['relative'], 'animation_definition')
                elif field in TEXTURE_FIELDS or field == 'file':
                    value = self.add(graph.file(value, context))['sha256']
                parts.append((key, op, value))
            return parts

        entity = graph.effective_view('entity', name)
        if not row.get('pdxmesh') and not row.get('attachments'):
            raise ValueError('no visual root')
        parts = signature(entity['nodes'], entity['relative'], 'entity')
        row['physical_id'] = digest(parts)
        return row['physical_id']

    def mesh_identity(self, symbol, signature):
        mesh = self.mesh(symbol)
        if not mesh or mesh.get('issue') or mesh.get('uncertain_slots'):
            raise ValueError('unresolved material')
        if 'surface_id' not in mesh:
            declaration = self.graph.effective_view('pdxmesh', symbol)
            nodes = [n for n in declaration['nodes'] if (n['key'] or '').lower() != 'file']
            model = self.files[mesh['file']]
            material = [(m['slot'], m['channel'], self.files[m['file']]['sha256'])
                        for m in mesh['materials']]
            mesh['surface_id'] = digest([model['sha256'], material, signature(nodes, model['path'], 'pdxmesh')])
        return mesh['surface_id']

    def link(self, catalog):
        rows = {r['entity']: r for r in catalog['rows']}
        # Direct mesh assignments survive an unresolved clone parent. Keep
        # them searchable without promoting the incomplete chain to a model.
        contenders = defaultdict(list)
        for name,row in rows.items():
            if row['status']!='blocked' or row.get('pdxmesh'):continue
            try:
                owner=self.graph.definition('entity',name)
            except INVALID:
                options=self.graph.index.get(('entity',name),())
                rank=max((r['layer'] for r in options),default=-1)
                for option in options:
                    if option['layer']==rank:
                        symbol=scalar(option['node']['value'],'pdxmesh')
                        if symbol:contenders[symbol].append(site(option,'candidate'))
                continue
            symbol=scalar(owner['node']['value'],'pdxmesh')
            mesh=self.mesh(symbol)
            if mesh:
                row['direct_mesh_site']=dict(pdxmesh=symbol,file=mesh['file'],source=site(owner,'active'))
        for name, ref in self.references.items():
            mesh = self.mesh(ref['pdxmesh'])
            if mesh:
                paths = {mesh['file'], *mesh['animations'], *(m.get('file') for m in mesh['materials'])}
                for k in paths:
                    if k:
                        self.files[k].setdefault('references', []).append(name)
        for name, row in rows.items():
            keys = {x['relative'].lower() for x in row['physical_files'] if x['relative'].lower().endswith(SUFFIXES)}
            if row.get('direct_mesh_site'):keys.add(row['direct_mesh_site']['file'])
            mesh = self.mesh(row.get('pdxmesh'))
            if mesh:
                keys.add(mesh['file'])
                keys.update(mesh['animations'])
                keys.update(m['file'] for m in mesh['materials'] if 'file' in m)
                row['mesh_file'] = mesh['file']
            if name in self.inherited:
                row['inherited_visual'] = True
            icons = [row.get(k, {}).get('icon_path') for k in ('relation', 'plugin_card')]
            for route in row.get('original_routes', []):
                icons.extend((route.get('dds'), (route.get('production') or {}).get('path')))
            keys.update(icon.replace('\\', '/').lower() for icon in icons if icon)
            for k in sorted(keys):
                if k in self.graph.files:
                    self.add(self.graph.files[k]).setdefault('entities', []).append(name)
            try:
                self.fingerprint(name, rows)
            except INCOMPLETE:
                pass  # Partial or ambiguous recipes are never physical equivalence proof.
        copies = defaultdict(list)
        orphans = []
        for key, entry in self.files.items():
            if entry.get('sha256') and not entry.get('ambiguous'):
                copies[entry['sha256']].append(key)
            if (key.endswith('.mesh') and entry.get('layer') == self.rank and not entry.get('entities')
                    and not entry.get('references')):
                entry['unlinked'] = 'declared' if any(
                    d['status'] == 'active' for d in entry.get('declarations', [])) else 'undeclared'
                orphans.append(key)
        same = {sha: paths for sha, paths in copies.items() if len(paths) > 1}
        reasons=Counter()
        for key in orphans:
            entry=self.files[key]
            decls=entry.get('declarations',[])
            candidates=[s for d in decls if d['status']=='active' for s in contenders.get(d['name'],())]
            if candidates:entry['entity_candidates']=candidates
            twins=[p for p in same.get(entry.get('sha256'),()) if p.endswith('.mesh') and
                   (self.files[p].get('entities') or self.files[p].get('references'))]
            if twins:entry['linked_copies']=twins
            if candidates or any(d['status']=='candidate' for d in decls):
                reason='conflict'
            elif twins:reason='copy'
            elif entry['unlinked']=='declared':reason='no_entity'
            elif decls:reason='shadowed'
            else:reason='no_declaration'
            entry['mesh_reason']=reason
            reasons[reason]+=1
            if not decls:
                # Read the embedded slots even when there is no PDX symbol.
                # A bare geometry match does not establish the effective paint.
                raw=dict(materials=[])
                try:self.materials(raw,self.graph.files[key],[])
                except INVALID as exc:raw['issue']=str(exc)
                entry['embedded']=raw
        catalog['physical_index'] = dict(schema=1, layers=self.layers, files=self.files, meshes=self.meshes,
                                         references=self.references,
                                         dependency_edges=[e for e in self.dependency_edges if e['source'] not in rows],
                                         copies=same, unlinked=orphans, issues=self.issues,
                                         repairs=[n for n in self.graph.resolution_notes
                                                  if n['kind']!='texture_basename'])
        catalog['physical_summary'] = dict(files=len(self.files), source_meshes=sum(
            k.endswith('.mesh') and v.get('layer') == self.rank for k, v in self.files.items()),
            unlinked=len(orphans), mesh_reasons=dict(reasons),
            overrides=sum(len(f.get('overrides', [])) for f in self.files.values()),
            copies=len(same), inherited=sum(bool(r.get('inherited_visual')) for r in rows.values()),
            supplemental=sum(len(r['memberships']) for r in self.references.values()),
            identified=sum('physical_id' in r for r in rows.values()), issues=len(self.issues))


def finish(catalog):
    groups = defaultdict(list)
    for row in catalog['rows']:
        if 'physical_id' in row:
            groups[row['physical_id']].append(row['entity'])
    shared = {key: names for key, names in groups.items() if len(names) > 1}
    catalog['physical_index']['shared'] = shared
    catalog['physical_summary'].update(appearances=len(groups), shared=len(shared))


def peer_meshes(snapshot, peers):
    """Read-only leads from other scans. No new dependency or visual identity."""
    index=(snapshot.get('catalog') or snapshot)['physical_index']
    matches=defaultdict(list)
    for label,peer in peers.items():
        data=(peer.get('catalog') or peer)['physical_index']
        for path,f in data['files'].items():
            if (not path.endswith('.mesh') or not f.get('sha256') or f.get('ambiguous')
                    or f.get('masked') or not (f.get('entities') or f.get('references'))):continue
            matches[f['sha256']].append(dict(source=label,path=path,entities=f.get('entities',[]),
                                             references=f.get('references',[])))
    return {path:matches[f['sha256']] for path in index.get('unlinked',())
            if (f:=index['files'][path]) and not f.get('ambiguous') and f.get('sha256') in matches}


def lookup(snapshot, path_or_sha):
    """Return original sites, not just the deduplicated entity or its country."""
    catalog = snapshot.get('catalog') or snapshot
    if 'physical_index' not in catalog:
        raise ValueError('Physical index unavailable. Rescan the source.')
    key = path_or_sha.replace('\\', '/').lower()
    index = catalog['physical_index']
    files = {k: f for k, f in index['files'].items() if k == key or f.get('sha256') == key}
    entities = {name for f in files.values() for name in f.get('entities', [])}
    rows = {}
    leaders = catalog.get('rows')
    if leaders is None:
        leaders = [m['source_inventory'] for m in snapshot['state']['models']]
        leaders.extend(n for s in snapshot['state']['sources'] for n in s.get('components', []) if not n['standalone'])
    for leader in [*leaders, *catalog.get('excluded_appearances', ())]:
        for item in (leader, *leader.get('aliases', [])):
            if item['entity'] in entities:
                rows[item['entity']] = dict(item, leader=leader['entity'], physical_id=leader.get('physical_id'))
    entities.update(n for f in files.values() for n in f.get('references', []))
    parents = defaultdict(list)
    for edge in index['dependency_edges']:
        parents[edge['target']].append(edge['source'])
    pending = list(entities)
    while pending:
        for name in parents[pending.pop()]:
            if name not in entities:
                entities.add(name)
                pending.append(name)
    edges = [e for e in (*catalog['edges'], *index['dependency_edges'])
             if e['source'] in entities or e['target'] in entities]
    references = {n:index['references'][n] for n in sorted(entities) if n in index['references']}
    return dict(files=files, rows=rows, edges=edges, references=references)
