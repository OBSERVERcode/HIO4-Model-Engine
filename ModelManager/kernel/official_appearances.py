"""Compare effective mounted appearances to a separate, local game + DLC index."""
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3

from hio4_game_install import valid_game_root
from hio4_game_library import packages, installed_root
from hio4_source_graph import SourceGraph, file_digest, file_stamp
from hio4_source_scan import scalar, walk, attachment_edges
from physical_index import PhysicalIndex, INCOMPLETE, digest, SUFFIXES

SCHEMA = 1


def options(query, roots):
    """Explicit game-library picks bypass automatic filtering."""
    mode = query.get('appearance_scope', 'new')
    if mode not in ('new', 'strict', 'all'):
        raise ValueError('无法识别批量导入的外观范围')
    if mode == 'all':
        return mode, None
    game = next((root for root in roots[:-1] if valid_game_root(root)), None)
    if game and installed_root(game, roots[-1]):
        return 'all', None
    if not game:
        if valid_game_root(roots[-1]):
            return 'all', None
        if mode == 'strict' or 'appearance_scope' in query:
            raise ValueError('请指定原版游戏目录以核对官方网格，或选择全部登记')
        return 'unavailable', None
    return mode, game


def inputs(game):
    """Include shadowed meshes too. A renamed copy is still an official mesh."""
    files, meshes = [], []
    roots = [game, *packages(game)]
    for root in roots:
        for top in ('gfx', 'interface', 'sound'):
            folder = root/top
            if not folder.is_dir() or not folder.resolve().is_relative_to(root):
                continue
            pending = [folder]
            while pending:
                with os.scandir(pending.pop()) as entries:
                    for item in entries:
                        if item.is_symlink() or (hasattr(item, 'is_junction') and item.is_junction()):
                            continue
                        if item.is_dir(follow_symlinks=False):
                            pending.append(item.path)
                        elif item.name.lower().endswith(SUFFIXES + ('.asset', '.gfx', '.sfx')):
                            st = item.stat()
                            files.append((item.path, st.st_size, st.st_mtime_ns, st.st_ctime_ns))
                            if item.name.lower().endswith('.mesh'):
                                meshes.append(item.path)
    return digest([SCHEMA, list(map(str, roots)), sorted(files)]), meshes


class Visuals:
    """Ignore symbol names, animation events and pool weights. Keep effective slots and sockets."""
    def __init__(self, index):
        self.index = index
        self.memo = {}
        self.surfaces = {}

    def surface(self, symbol):
        if symbol not in self.surfaces:
            mesh = self.index.mesh(symbol)
            if not mesh:
                raise ValueError('missing mesh declaration')
            def content(key):
                f = self.index.files[key]
                if f.get('ambiguous'):
                    raise ValueError('ambiguous file')
                return f['sha256']
            geometry = content(mesh['file'])
            materials = [(m['slot'], m['channel'], content(m['file'])) for m in mesh['materials']]
            if mesh.get('issue') or mesh.get('uncertain_slots'):
                raise ValueError('incomplete material')
            self.surfaces[symbol] = geometry, digest([geometry, sorted(materials, key=repr)])
        return self.surfaces[symbol]

    def only_game(self, name, layer, stack=()):
        # Some stock meshes have ambiguous material slots. In that case never
        # infer a recolour from the entity name or from the country tag.
        if name in stack:
            return False
        source = self.index.graph.effective_view('entity', name)
        if source['layer'] != layer:
            return False
        nodes = source['nodes']
        if parent := scalar(source['node']['value'], 'clone'):
            if not self.only_game(parent, layer, (*stack, name)):
                return False
        if symbol := scalar(nodes, 'pdxmesh'):
            mesh = self.index.mesh(symbol)
            if not mesh or mesh['declaration']['layer'] != layer:
                return False
            if any(self.index.files[key]['layer'] != layer
                   for key in [mesh['file'], *(m['file'] for m in mesh['materials'])]):
                return False
        for n in walk(nodes):
            if (n['key'] or '').lower() == 'attach' and isinstance(n['value'], list):
                for _, _, target in attachment_edges(n['value']):
                    if not self.only_game(target, layer, (*stack, name)):
                        return False
        return True

    def resolve(self, name, stack=()):
        if name in self.memo:
            return self.memo[name]
        if name in stack:
            raise ValueError('attach cycle')
        nodes = self.index.graph.effective_view('entity', name)['nodes']
        symbol = scalar(nodes, 'pdxmesh')
        geometry, paint = self.surface(symbol) if symbol else (None, None)
        meshes = {geometry} if geometry else set()
        children = []
        for n in walk(nodes):
            if (n['key'] or '').lower() == 'attach' and isinstance(n['value'], list):
                for slot, joint, target in attachment_edges(n['value']):
                    child = self.resolve(target, (*stack, name))
                    children.append((slot, joint, child['appearance']))
                    meshes.update(child['meshes'])
        if not meshes:
            raise ValueError('no physical mesh')
        result = dict(appearance=digest([paint, sorted(children, key=repr)]), surface=paint,
                      geometry=geometry, meshes=sorted(meshes), attached=bool(children))
        self.memo[name] = result
        return result


def build(game, index_path, meshes):
    graph = SourceGraph(game, index_path=index_path, asset_mode=True)
    idx = PhysicalIndex(graph, baseline=True)
    visuals = Visuals(idx)
    entities = {}
    missing = []
    for name in sorted(graph.primary_entities):
        try:
            entities[name] = visuals.resolve(name)
        except INCOMPLETE:
            missing.append(name)
    geometry = defaultdict(list)
    for path in sorted(meshes):
        geometry[file_digest(*file_stamp(path)).hex()].append(Path(path).relative_to(game).as_posix())
    return dict(entities=entities, geometry=geometry, unresolved=missing,
                packages=[Path(p).relative_to(game).as_posix() for p in graph.mounted_content],
                diagnostics=len(graph.errors))


def baseline(game, index_path):
    stamp, meshes = inputs(game)
    if not meshes:
        raise ValueError('游戏目录中没有可用的官方网格，无法建立基准')
    path = ':memory:'
    if index_path:
        folder = Path(index_path).parent / 'knowledge'
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / 'official_appearances_v1.sqlite'
    with closing(sqlite3.connect(path, timeout=20)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS baselines(root TEXT PRIMARY KEY, stamp TEXT, checksum TEXT, payload TEXT)')
        db.execute('''CREATE VIEW IF NOT EXISTS official_meshes AS
            SELECT baselines.root, j.key AS sha256, p.value AS path
            FROM baselines, json_each(payload,'$.geometry') j, json_each(j.value) p''')
        db.execute('''CREATE VIEW IF NOT EXISTS official_entities AS
            SELECT baselines.root, j.key AS entity, json_extract(j.value,'$.appearance') AS appearance,
                json_extract(j.value,'$.geometry') AS main_mesh, json_extract(j.value,'$.meshes') AS meshes
            FROM baselines, json_each(payload,'$.entities') j''')
        row = db.execute('SELECT checksum,payload FROM baselines WHERE root=? AND stamp=?',
                         (str(game), stamp)).fetchone()
        if row and digest(row[1]) == row[0]:
            return json.loads(row[1]), stamp, True
        data = build(game, index_path, meshes)
        if inputs(game)[0] != stamp:
            raise ValueError('建立基准期间游戏或 DLC 文件已变化，请重新扫描')
        payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
        with db:
            db.execute('INSERT OR REPLACE INTO baselines VALUES(?,?,?,?)',
                       (str(game), stamp, digest(payload), payload))
        return data, stamp, False


def classify(catalog, index, mode, game, index_path):
    if not game:
        catalog['appearance_filter'] = dict(mode=mode, excluded=0)
        return
    base, stamp, hit = baseline(game, index_path)
    official = base['geometry']
    appearances = {}
    for name, record in base['entities'].items():
        appearances.setdefault(record['appearance'], name)
    visuals = Visuals(index)
    kept, excluded = [], []
    counts = Counter()
    layer = index.graph.roots.index(game)

    def compare(row):
        name = row['entity']
        # The model may have a valid mesh but an unresolved material. Preserve the
        # dependency evidence even when the existing full recipe hash is absent.
        try:
            visual = visuals.resolve(name)
        except INCOMPLETE:
            files = row.get('physical_files', [])
            meshes = [index.files.get(f['relative'].lower(), {}) for f in files
                      if f['relative'].lower().endswith('.mesh')]
            if meshes and name in base['unresolved'] and all(f.get('layer') == layer for f in files):
                try:
                    if visuals.only_game(name, layer):
                        return 'official', name
                except INCOMPLETE:
                    pass
            if mode == 'strict' and any(f.get('layer') == layer or f.get('sha256') in official for f in meshes):
                return 'official_mesh', None
            if meshes and not row.get('attachments') and all(f.get('sha256') and f['sha256'] not in official for f in meshes):
                return 'new_mesh', None
            return 'review', None
        same = appearances.get(visual['appearance'])
        if same:
            return 'official', name if base['entities'].get(name, {}).get('appearance') == visual['appearance'] else same
        match = next((sha for sha in visual['meshes'] if sha in official), None)
        if match and mode == 'strict':
            return 'official_mesh', official[match][0]
        if visual['attached'] or not visual['geometry']:
            return 'assembly', None
        if match:
            return 'repaint', official[match][0]
        return 'new_mesh', None

    for row in catalog['rows']:
        reason, match = compare(row)
        row['appearance_origin'] = reason
        if match:
            row['official_reference'] = match
        counts[reason] += 1
        if reason in ('official', 'official_mesh') or (reason == 'review' and mode == 'strict'):
            # Keep every original site and alias in the draft, without duplicating
            # machine-specific runtime file lists in the saved project.
            evidence = {k:v for k,v in row.items() if k not in
                        ('physical_files', 'runtime_dependencies', 'attached_to')}
            evidence['physical_files'] = [{k:f[k] for k in ('layer','relative') if k in f}
                                          for f in row.get('physical_files', [])]
            excluded.append(evidence)
        else:
            if reason == 'review':
                row['default_selected'] = False
            kept.append(row)
    catalog['rows'] = kept
    catalog['excluded_appearances'] = excluded
    catalog['appearance_filter'] = dict(mode=mode, stamp=stamp, cached=hit, excluded=len(excluded),
        retained=len(kept), reasons=dict(counts), packages=len(base['packages']),
        official_entities=len(base['entities']), official_meshes=len(official),
        unresolved=len(base['unresolved']), diagnostics=base['diagnostics'])
    blocked = {a['entity'] for row in [*excluded, *(r for r in kept if r['appearance_origin']=='review')] for a in [row,*row.get('aliases', [])]}
    catalog['selected_entries'] = [r for r in catalog['selected_entries'] if r['entity'] not in blocked]


def browse(data):
    """List cached evidence by install fingerprint, omitting absolute installation paths."""
    from project_library import plain, read_only
    path=data/'knowledge'/'official_appearances_v1.sqlite'
    if not path.exists():
        path=data/'知识库'/path.name  # v160 read-only fallback until the first new scan
    if not plain(path.parent,True) or not plain(path):return {}
    entities,meshes=[],[]
    try:
        with closing(read_only(path)) as db:
            for stamp,checksum,payload in db.execute('SELECT stamp,checksum,payload FROM baselines ORDER BY stamp'):
                if digest(payload)!=checksum:raise ValueError('baseline')
                base=json.loads(payload)
                files=base['geometry']
                for sha,paths in files.items():
                    meshes.append(dict(sha256=sha,paths=paths,installation=stamp[:12]))
                for name,record in base['entities'].items():
                    paths=sorted({path for sha in record['meshes'] for path in files.get(sha,[])})
                    entities.append(dict(entity=name,paths=paths,installation=stamp[:12],**record))
    except (sqlite3.Error,OSError,ValueError,KeyError,TypeError,AttributeError):
        return dict(baseline_error=True)
    return dict(official=entities,meshes=meshes)
