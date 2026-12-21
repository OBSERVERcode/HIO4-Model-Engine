"""Portable inventory of installed game resources. Stores names and relative paths only."""
from pathlib import Path
import json
import os
import tempfile
from hio4_game_install import find_game_root, valid_game_root

INDEX = Path(__file__).with_name('game_library.json')


def packages(game):
    for container in ('integrated_dlc', 'dlc'):
        for root in sorted((game / container).glob('*')):
            if (root/'gfx').is_dir() and root.resolve().is_relative_to(game):
                yield root


def installed_root(game, path):
    if not game or not path or not valid_game_root(game):
        return None
    game, path = Path(game).resolve(), Path(path).resolve()
    if not path.is_relative_to(game):
        return None
    for root in [game, *packages(game)]:
        if path == root or path.is_relative_to(root/'gfx'):
            return root
    return None


def build_index(game):
    from hio4_source_graph import read_declarations
    rows, issues = [], []
    for root in [game, *packages(game)]:
        package = root.relative_to(game).as_posix()
        for folder, dirs, names in os.walk(root/'gfx'):
            dirs.sort()
            for name in sorted(names):
                ext = Path(name).suffix.lower()
                if ext not in ('.mesh','.anim','.dds','.asset','.gfx','.tga'):
                    continue
                path = Path(folder)/name
                rel = path.relative_to(root).as_posix()
                kind = 'icon' if ext == '.dds' and rel.lower().startswith(('gfx/interface/equipmentdesigner/','gfx/interface/technologies/')) else ext[1:]
                rows.append([kind, package, rel, ''])
                if ext != '.asset':
                    continue
                declarations, diagnostic = read_declarations(path)
                if diagnostic:
                    issues.append([package,rel,diagnostic['error'][:150],
                                   'recovered='+str(diagnostic.get('recovered_declarations',0))])
                for typ, name, _ in declarations:
                    if typ == 'entity':
                        rows.append(['entity',package,rel,name])
    packed = [f.relative_to(game).as_posix() for f in (game/'dlc').glob('*/*.zip')]
    from zipfile import ZipFile, BadZipFile
    for package in packed:
        try:
            with ZipFile(game/package) as data:
                for rel in data.namelist():
                    ext = Path(rel).suffix.lower()
                    if rel.startswith('gfx/') and ext in ('.mesh','.anim','.dds','.asset','.gfx','.tga'):
                        rows.append([ext[1:],package,rel,''])
        except (OSError, BadZipFile) as exc:
            issues.append([package,'',str(exc)[:150]])
    return dict(schema=1, rows=rows, issues=issues, archives=packed)


def library_query(q):
    root = find_game_root(q.get('game_root'))
    if not root or not valid_game_root(root):
        raise ValueError('请先设置有效的游戏目录')
    game = Path(root).resolve()
    if q.get('refresh') or not INDEX.exists():
        data = build_index(game)
        with tempfile.NamedTemporaryFile('w', dir=INDEX.parent, encoding='utf-8',delete=False) as out:
            json.dump(data, out, ensure_ascii=False, separators=(',',':'))
        Path(out.name).replace(INDEX)
    else:
        data = json.loads(INDEX.read_bytes())
    kind, query = q.get('kind','entity'), q.get('search','').lower().split()
    visible = []
    count = 0
    for typ, package, rel, entity in data['rows']:
        if kind != 'all' and kind != typ:
            continue
        if not all(token in (package+' '+rel+' '+entity).lower() for token in query):
            continue
        count += 1
        if len(visible) >= 80:
            continue
        source = (game / package).resolve()
        file = (source / rel).resolve()
        if not source.is_relative_to(game) or not file.is_relative_to(source/'gfx'):
            continue
        visible.append(dict(kind=typ, package=package, source=str(source), relative=rel,
                            path=(str(source)+'!/'+rel if package in data['archives'] else str(file)), available=file.is_file(), entity=entity))
    return dict(rows=visible, count=count, game_root=str(game), issues=data['issues'], archives=data['archives'])
