"""Static extraction of model and equipment-designer resources."""
from collections import Counter, OrderedDict, defaultdict
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import posixpath
import re
import shutil
import stat
import struct
from tempfile import TemporaryDirectory
from uuid import uuid4
from zipfile import ZipFile

from hio4_game_install import find_game_root
from hio4_source_graph import (
    SourceGraph, declaration_signature, file_digest, file_stamp, game_resource_path,
    pdx_records, render,
)
from hio4_source_scan import fields, parse, scalar, walk


IMAGE_TYPES = {'.dds', '.tga', '.png', '.jpg', '.jpeg'}
FILE_TYPES = IMAGE_TYPES | {'.mesh', '.anim', '.shader', '.fxh', '.hlsl', '.fx',
                            '.lua', '.wav', '.ogg', '.asset', '.gfx', '.sfx', '.txt'}
RESOURCE_FOLDERS = {'gfx', 'interface', 'sound'}
TEXTURE_FIELDS = {'texturefile', 'texture_diffuse', 'texture_normal', 'texture_specular',
                  'masking_texture', 'animationtexturefile'}
MODEL_KINDS = {'entity', 'pdxmesh', 'mesh'}
ROOT_PATH = re.compile(r'^(?:gfx|interface|sound)/', re.I)
SHADER_INCLUDE = re.compile(r'(?m)^\s*#\s*include\s*[<"]([^">\r\n]+)[">]')
MATERIAL_CHANNELS = {'diff': 'texture_diffuse', 'n': 'texture_normal', 'spec': 'texture_specular'}


def identifier(parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()[:24]


def archive_relative(name):
    path = PurePosixPath(name.replace('\\', '/'))
    if path.is_absolute() or '..' in path.parts or ':' in name:
        return None
    if path.parts and path.parts[0].lower() not in RESOURCE_FOLDERS and len(path.parts) > 1:
        path = PurePosixPath(*path.parts[1:])
    if path.parts and path.parts[0].lower() in RESOURCE_FOLDERS and path.suffix.lower() in FILE_TYPES:
        return path
    return None


def mount_zip(source, directory):
    directory.mkdir()
    seen = set()
    with ZipFile(source) as archive:
        for member in archive.infolist():
            relative = archive_relative(member.filename)
            if relative is None or member.is_dir() or stat.S_ISLNK(member.external_attr >> 16):
                continue
            if str(relative).casefold() in seen:
                raise ValueError('Duplicate virtual path in archive: ' + str(relative))
            seen.add(str(relative).casefold())
            target = directory.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as stream, target.open('xb') as output:
                shutil.copyfileobj(stream, output)


def descriptor_metadata(directory):
    try:
        nodes = parse((directory / 'descriptor.mod').read_text('utf-8-sig'))
    except (OSError, ValueError, RecursionError):
        return None, []
    dependencies = dict.fromkeys(item['value'] for block in fields(nodes, 'dependencies')
                                 if isinstance(block, list) for item in block
                                 if isinstance(item['value'], str))
    return scalar(nodes, 'name'), list(dependencies)


def local_workshop_dependencies(source, game, explicit):
    """Resolve exact descriptor names inside the source and game's Steam libraries."""
    candidates, explicit_names = defaultdict(set), defaultdict(set)
    roots = []
    if source.parent.name == '394360' and source.parent.parent.name == 'content':
        roots.append(source.parent)
    if game:
        roots.append(Path(game).parents[1] / 'workshop/content/394360')
    for path in explicit:
        name, _ = descriptor_metadata(path)
        if name:
            explicit_names[name.casefold()].add(path)

    @lru_cache(maxsize=None)
    def installed_names():
        for root in dict.fromkeys(roots):
            if not root.is_dir():
                continue
            for path in sorted(root.iterdir()):
                name, _ = descriptor_metadata(path)
                if name:
                    candidates[name.casefold()].add(path.resolve())
        return candidates

    ordered, notes = [], {}
    visiting, visited = set(), set()

    def visit(path):
        if path in visited:
            return
        visiting.add(path)
        _, names = descriptor_metadata(path)
        for name in names:
            key = name.casefold()
            choices = explicit_names.get(key) or installed_names().get(key, set())
            if len(choices) != 1:
                notes[key] = dict(name=name, status='ambiguous' if choices else 'missing')
                continue
            target = next(iter(choices))
            if target in visiting:
                notes[key] = dict(name=name, status='cycle')
                continue
            visit(target)
            if target not in explicit and target not in ordered:
                ordered.append(target)
        visiting.remove(path)
        visited.add(path)

    visit(source)
    for path in explicit:
        visit(path)
    return ordered, list(notes.values())


@contextmanager
def asset_workspace(query):
    raw_source = query.get('source_path')
    if not isinstance(raw_source, str) or not raw_source.strip():
        raise ValueError('Choose a resource source.')
    source = Path(raw_source).resolve()
    data = Path(os.environ.get('HIO4_STUDIO_DATA', Path(__file__).resolve().parents[1] / 'data'))
    extra = [Path(p).resolve() for p in query.get('dependency_roots', []) if p]
    game = find_game_root(query.get('game_root') or '') if query.get('use_game', True) else ''
    roots = []
    if game:
        base = Path(game).resolve()
        # Packed base DLC supplies fallback files. Explicit dependencies are higher layers.
        roots.extend(sorted((base / 'dlc').glob('*/*.zip')))
        roots.append(base)
    installed, dependency_notes = local_workshop_dependencies(source, game, extra)
    roots = list(dict.fromkeys([*roots, *installed, *extra]))
    roots = [path for path in roots if path != source]

    with TemporaryDirectory(prefix='hio4_resource_archives_') as temp:
        labels = {}

        def mount(path, index):
            if path.is_file() and path.suffix.lower() == '.zip':
                directory = Path(temp).resolve() / str(index)
                mount_zip(path, directory)
                labels[str(directory)] = path.name
                return directory
            if not path.is_dir():
                raise ValueError('Resource source must be a folder or ZIP archive.')
            labels[str(path)] = path.name
            return path

        dependencies = [mount(path, index) for index, path in enumerate(roots)]
        graph = SourceGraph(mount(source, len(roots)), dependencies,
                            index_path=data / 'asset_declarations_v2.sqlite',
                            asset_mode=True)
        yield AssetWorkspace(graph, labels, str(source), dependency_notes)


@lru_cache(maxsize=4096)
def mesh_images(path, size, modified):
    data = Path(path).read_bytes()
    textures, blocks, shapes = [], [], defaultdict(int)
    for start, end, prop, _, raw in pdx_records(data):
        if prop is None:
            marker = data[start:end].rstrip(b'\0')
            label = marker.lstrip(b'[')
            depth = len(marker) - len(label)
            blocks[depth - 1:] = [label.decode('latin1')]
            if depth == 3 and blocks[-1] == 'mesh':
                shape = blocks[1]
                shapes[shape] += 1
            continue
        if raw is None:
            continue
        value = raw.rstrip(b'\0').decode('latin1')
        if Path(value).suffix.lower() not in IMAGE_TYPES:
            continue
        material = (blocks[1], shapes[blocks[1]] - 1) if len(blocks) == 4 and blocks[2:] == ['mesh', 'material'] else None
        textures.append((material, MATERIAL_CHANNELS.get(prop), value))
    return tuple(textures), tuple((shape, index) for shape, count in shapes.items() for index in range(count))


def overridden_images(materials, settings):
    ignored = set()
    for item in settings:
        name = scalar(item, 'name')
        raw_index = scalar(item, 'index')
        if raw_index is not None and not raw_index.isdecimal():
            continue
        index = int(raw_index) if raw_index is not None else None
        targets = [slot for slot in materials if (not name or name == slot[0])
                   and (index is None or index == slot[1])]
        if len(targets) != 1:
            continue
        for channel in MATERIAL_CHANNELS.values():
            if scalar(item, channel):
                ignored.add((targets[0], channel))
    return ignored


class AssetWorkspace:
    def __init__(self, graph, labels, source, dependency_notes):
        self.graph = graph
        self.source = source
        self.primary = len(graph.roots) - 1
        self.labels = [labels[str(root)] for root in graph.roots]
        self.dependency_notes = dependency_notes
        self.by_name = defaultdict(list)
        self.file_queries = {}
        self.complete_chains = OrderedDict()
        for virtual, value in graph.files.items():
            if Path(virtual).suffix.lower() in FILE_TYPES:
                self.by_name[virtual.rsplit('/', 1)[-1]].append(value)

    def is_primary(self, info):
        return info['layer'] == self.primary and not info.get('content_package')

    @staticmethod
    def designer_path(path):
        return path.replace('\\', '/').removeprefix('/').casefold().startswith('gfx/interface/equipmentdesigner/')

    def registered_icons(self):
        icons = set()
        for virtual, info in self.graph.files.items():
            if (not virtual.endswith('.txt') or '/equipmentdesigner/graphic_db/' not in virtual
                    or not self.is_primary(info)):
                continue
            try:
                nodes = parse(Path(info['path']).read_text('utf-8-sig'))
            except (OSError, ValueError, RecursionError):
                continue
            for node in walk(nodes):
                if (node['key'] or '').lower() == 'icons' and isinstance(node['value'], list):
                    icons.update(n['value'] for n in node['value']
                                 if n['key'] is None and isinstance(n['value'], str))
        return icons

    def entries(self):
        entries, mesh_names, mesh_files, icon_files = [], set(), set(), set()
        registered = self.registered_icons()
        for (kind, name), declarations in self.graph.index.items():
            if kind not in ('entity', 'pdxmesh', 'spritetype'):
                continue
            own = [item for item in declarations if self.is_primary(item)]
            info = own[-1] if own else declarations[-1]
            body = info['node']['value']
            if kind == 'entity':
                mesh_names.update(scalar(item['node']['value'], 'pdxmesh') for item in own)
            if kind == 'pdxmesh':
                for item in own:
                    if filename := scalar(item['node']['value'], 'file'):
                        found, _ = self.find_file(filename, item['relative'])
                        if found:
                            mesh_files.add(found['relative'].casefold())
            if kind == 'spritetype':
                filenames = [raw for item in (own or [info])
                             if (raw := scalar(item['node']['value'], 'texturefile'))]
                designer = any(self.designer_path(path) for path in filenames)
                if name not in registered and not (own and designer):
                    continue
                for raw in filenames:
                    found, _ = self.find_file(raw, info['relative'])
                    if found:
                        icon_files.add(found['relative'].casefold())
            elif not own:
                continue
            entries.append(dict(kind=kind, name=name, source=info['relative']))
        entries = [item for item in entries if item['kind'] != 'pdxmesh' or item['name'] not in mesh_names]
        for virtual, info in self.graph.files.items():
            if not self.is_primary(info):
                continue
            kind = None
            if virtual.endswith('.mesh') and virtual not in mesh_files:
                kind = 'mesh'
            if self.designer_path(virtual) and Path(virtual).suffix in IMAGE_TYPES and virtual not in icon_files:
                kind = 'image'
            if kind:
                entries.append(dict(kind=kind, name=info['relative'], source=info['relative']))
        return sorted(entries, key=lambda item: (item['kind'], item['name'].casefold(), item['name']))

    def describe(self, info):
        package = info.get('content_package')
        return {
            'relative': info['relative'],
            'source': Path(package).name if package else self.labels[info['layer']],
            'layer': info['layer'],
            **({'line': info['node']['line']} if 'node' in info else {}),
        }

    def file_keys(self, raw, context):
        raw = raw.replace('\\', '/')
        if ':' in raw or '\0' in raw or raw.startswith('//'):
            raise ValueError('Unsafe resource path')
        rooted = raw.startswith('/')
        raw = raw.removeprefix('/')
        if rooted and not ROOT_PATH.match(raw):
            raise ValueError('Unsafe resource path')
        keys = [raw]
        if context and not rooted and not ROOT_PATH.match(raw):
            keys.insert(0, posixpath.join(posixpath.dirname(context), raw))
        normalized = list(dict.fromkeys(posixpath.normpath(key).casefold() for key in keys))
        safe = [key for key in normalized if key != '..' and not key.startswith('../')]
        if not safe:
            raise ValueError('Unsafe resource path')
        if '..' in raw.split('/') and not all(ROOT_PATH.match(key) for key in safe):
            raise ValueError('Unsafe resource path')
        return raw, safe

    def find_file(self, value, context):
        query = (value, context)
        if query not in self.file_queries:
            self.file_queries[query] = self.lookup_file(value, context)
        return self.file_queries[query]

    def lookup_file(self, value, context):
        try:
            raw, keys = self.file_keys(value, context)
        except ValueError:
            return None, ('unsafe_path', [])
        suffix = Path(raw).suffix.lower()
        for key in keys:
            file = self.graph.files.get(key)
            if file:
                try:
                    self.graph.check_content_collision(file)
                    return file, None
                except (OSError, ValueError):
                    variants = [file, *(dict(file, path=path, content_package=str(Path(path).parents[len(PurePosixPath(file['relative']).parts) - 1]))
                                         for path in file.get('alternatives', []))]
                    return None, ('file_conflict', variants)
        if not ROOT_PATH.match(raw) and '/' not in raw:
            if suffix in IMAGE_TYPES | {'.mesh', '.anim', '.wav', '.ogg'}:
                options = self.by_name.get(raw.casefold(), [])
                if suffix in ('.dds','.tga'):
                    from resource_evidence import model_textures
                    options=model_textures(options,context)
                if options and all(not file.get('alternatives') for file in options):
                    try:
                        if len(options) == 1 or len({file_digest(*file_stamp(file['path'])) for file in options}) == 1:
                            return min(options, key=lambda file: (-file['layer'], file['relative'])), None
                    except OSError:
                        return None, ('unreadable_file', [])
                    return None, ('file_conflict', options)
        return None, ('missing_file', [])

    def resolve(self, entry, choices=None):
        resolver = ResourceResolver(self, choices or {})
        name, kind = entry['name'], entry['kind']
        if kind in {'image', 'mesh'}:
            resolver.add_file(name, None)
        else:
            resolver.visit(kind, name)
        return resolver.report(entry)

    def reusable_chain(self, kind, name, context):
        key = (kind, name)
        if key in self.complete_chains:
            self.complete_chains.move_to_end(key)
            return self.complete_chains[key]
        resolver = ResourceResolver(self, {}, cache_children=False)
        resolver.visit(kind, name, context)
        if resolver.issues:
            return None
        result = (resolver.declarations, resolver.files, resolver.mesh_views)
        self.complete_chains[key] = result
        if len(self.complete_chains) > 4096:
            self.complete_chains.popitem(last=False)
        return result


class ResourceResolver:
    def __init__(self, workspace, choices, cache_children=True):
        self.workspace = workspace
        self.graph = workspace.graph
        self.choices = choices
        self.cache_children = cache_children and not choices
        self.files = {}
        self.declarations = {}
        self.issues = {}
        self.applied = set()
        self.visiting = set()
        self.mesh_views = set()

    def issue(self, code, reference, context, choices=()):
        candidates = {}
        for option in choices:
            summary = self.workspace.describe(option)
            if option.get('alternatives') and 'node' not in option:
                summary['source'] = Path(option['path']).parent.name + ' / ' + summary['source']
            if 'node' in option:
                body = option['node']['value']
                summary['hints'] = {key: value for key in ('clone', 'pdxmesh', 'file', 'type', 'texturefile')
                                    if (value := scalar(body, key))}
                version = identifier(option['node']['code'])
            else:
                try:
                    version = file_digest(*file_stamp(option['path'])).hex()
                except OSError:
                    continue
            token = identifier((summary, option.get('kind'), option.get('name'), version))
            candidates[token] = (dict(summary, id=token), option)
        key = identifier((code, reference, context, sorted(candidates)))
        if picked := self.choices.get(key):
            if picked in candidates:
                self.applied.add(key)
                return candidates[picked][1]
        self.issues[key] = dict(id=key, code=code, reference=reference, context=context or '',
                                candidates=[summary for summary, _ in candidates.values()])
        return None

    def add_file(self, raw, context, mesh_settings=()):
        info, problem = self.workspace.find_file(raw, context)
        if problem:
            code, options = problem
            info = self.issue(code, raw, context, options)
        if not info:
            return None
        token = info['path']
        extension = Path(info['relative']).suffix.lower()
        if token in self.files and extension != '.mesh':
            return info
        self.files[token] = info
        try:
            if extension == '.mesh':
                images, materials = mesh_images(*file_stamp(token))
                ignored = overridden_images(materials, mesh_settings)
                view = (token, frozenset(ignored))
                if view not in self.mesh_views:
                    self.mesh_views.add(view)
                    for material, channel, image in images:
                        if (material, channel) not in ignored:
                            self.add_file(image, info['relative'])
            if extension in {'.shader', '.fxh', '.hlsl', '.fx'}:
                for include in SHADER_INCLUDE.findall(Path(token).read_text('utf-8-sig')):
                    self.add_file(include, info['relative'])
        except (OSError, UnicodeError, ValueError, struct.error, IndexError):
            self.issue('unreadable_resource_format', info['relative'], context)
        return info

    def definition(self, kind, name, context):
        if kind == 'particle_definition':
            variants = [item for item in self.graph.index.get(('particle', name), ())
                        if item['node']['key'].lower() == 'particle']
            if not variants:
                self.issue('missing_declaration', f'particle {name}', context)
                return None
            layer = max(item['layer'] for item in variants)
            options = [item for item in variants if item['layer'] == layer]
            if len({declaration_signature(item['node']['value']) for item in options}) > 1:
                return self.issue('symbol_conflict', f'particle {name}', context, options)
            return options[-1]
        try:
            return self.graph.definition(kind, name)
        except (OSError, ValueError) as err:
            if str(err).startswith('Ambiguous definition:'):
                records = self.graph.index[(kind, name)]
                visible = max(item['layer'] for item in records)
                return self.issue('symbol_conflict', f'{kind} {name}', context,
                                  (item for item in records if item['layer'] == visible))
            code = 'missing_declaration' if (kind, name) not in self.graph.index else 'declaration_conflict'
            self.issue(code, f'{kind} {name}', context)
            return None

    def visit(self, kind, name, from_file=None, supplied=None):
        key = (kind, name) if supplied is None else (kind, name, supplied['relative'], supplied['node']['line'])
        if key in self.visiting:
            self.issue('reference_cycle', f'{kind} {name}', from_file)
            return
        if key in self.declarations:
            return
        if from_file and supplied is None and self.cache_children:
            chain = self.workspace.reusable_chain(kind, name, from_file)
            if chain and self.visiting.isdisjoint(chain[0]):
                declarations, files, mesh_views = chain
                self.declarations.update(declarations)
                self.files.update(files)
                self.mesh_views.update(mesh_views)
                return
        definition = supplied or self.definition(kind, name, from_file)
        if not definition:
            return
        self.visiting.add(key)
        body = definition['node']['value']
        relative = definition['relative']
        self.declarations[key] = definition
        parent = scalar(body, 'clone')
        if parent == name:
            try:
                self.visit(kind, parent, relative, supplied=self.graph.self_clone_base(kind, name, definition))
            except (ValueError, OSError):
                self.issue('self_clone_conflict', f'{kind} {name}', relative)
        elif parent:
            self.visit(kind, parent, relative)

        mesh = scalar(body, 'file') if kind == 'pdxmesh' else None
        settings = [node['value'] for node in body if (node['key'] or '').lower() == 'meshsettings'
                    and isinstance(node['value'], list)]
        model = self.add_file(mesh, relative, settings) if mesh else None
        material_context = model['relative'] if model else relative
        is_particle_wrapper = definition['node']['key'].lower() == 'pdxparticle'
        for node in walk(body):
            field, value = (node['key'] or '').lower(), node['value']
            if isinstance(value, list):
                if field == 'attach':
                    for child in value:
                        if child['key'] and child['key'].lower() != 'name' and isinstance(child['value'], str):
                            self.visit('entity', child['value'], relative)
                if kind == 'pdxmesh' and field == 'animation' and (anim := scalar(value, 'type')):
                    self.visit('animation', anim, relative)
                continue
            if not value:
                continue
            if field == 'pdxmesh':
                self.visit('pdxmesh', value, relative)
            elif field == 'type' and is_particle_wrapper:
                self.visit('particle_definition', value, relative)
            elif field in ('particle', 'soundeffect', 'light') or (field == 'falloff' and kind == 'soundeffect'):
                self.visit(field, value, relative)
            elif field == 'sound' and kind == 'soundeffect':
                self.visit('sound', value, relative)
            elif field == 'file' and value != mesh:
                context = 'sound/root.asset' if kind == 'sound' and not ROOT_PATH.match(value) else relative
                self.add_file(value, context)
            elif field in TEXTURE_FIELDS:
                self.add_file(value, material_context if field.startswith('texture_') else relative)
            elif field in ('shader_file', 'effectfile'):
                self.add_file(value, relative)
        self.visiting.remove(key)

    def report(self, entry):
        return dict(entry, status='partial' if self.issues else 'resolved',
                    files=list(self.files.values()), declarations=list(self.declarations.values()),
                    issues=list(self.issues.values()), applied=sorted(self.applied))


def compact_result(result, workspace):
    return {
        **{key: result[key] for key in ('kind', 'name', 'source', 'status', 'issues', 'applied')},
        'files': [workspace.describe(file) for file in result['files']],
        'declarations': [dict(workspace.describe(item), kind=item['kind'], name=item['name'])
                         for item in result['declarations']],
    }


def asset_action(query):
    with asset_workspace(query) as workspace:
        if query['action'] == 'asset_scan':
            rows = []
            for entry in workspace.entries():
                result = workspace.resolve(entry)
                rows.append(dict(entry, status=result['status'], files=len(result['files']),
                                 issues=len(result['issues'])))
            return dict(entries=rows, counts=dict(Counter(row['kind'] for row in rows)),
                        issues=sum(row['issues'] for row in rows), parse_errors=len(workspace.graph.errors),
                        cached_declarations=workspace.graph.index_cache_hits,
                        dependency_notes=workspace.dependency_notes)
        if query['action'] == 'asset_detail':
            entry = requested_entry(query['entry'],workspace)
            return compact_result(workspace.resolve(entry, query.get('choices')), workspace)
        if query['action'] == 'asset_export':
            return export_assets(workspace, query)
        raise ValueError('Unknown resource action.')


def requested_entry(entry,workspace=None):
    name, kind = entry['name'], entry['kind']
    if kind not in MODEL_KINDS | {'image', 'spritetype'} or not isinstance(name, str) or not name.strip():
        raise ValueError('Invalid resource entry.')
    if kind == 'image' and not AssetWorkspace.designer_path(name):
        # Plugin registries may deliberately point to a technology illustration.
        from unified_scan import registry
        if workspace and not hasattr(workspace,'plugin_icons'):
            workspace.plugin_icons={c['icon'].casefold() for group in registry(workspace.source)[0].values() for c in group}
        if not workspace or not name.lower().endswith('.dds') or name.casefold() not in workspace.plugin_icons:
            raise ValueError('Image is outside the equipment designer.')
    if kind == 'mesh' and not name.lower().endswith('.mesh'):
        raise ValueError('Invalid mesh path.')
    return dict(kind=kind, name=name, source=entry.get('source', ''))


def export_assets(workspace, query):
    output = Path(query['output_path']).resolve(strict=True)
    if not output.is_dir() or any(output.is_relative_to(root) for root in workspace.graph.roots):
        raise ValueError('Choose a separate extraction folder outside the source and dependencies.')
    entries = [requested_entry(item,workspace) for item in query['entries']]
    if not entries:
        raise ValueError('Select resources to extract.')
    selections = query.get('choices', {})
    files, declarations, rows = {}, {}, []
    for entry in entries:
        key = entry['kind'] + ':' + entry['name']
        result = workspace.resolve(entry, selections.get(key))
        if set(result['applied']) != set(selections.get(key, {})):
            raise ValueError('Resource evidence changed. Review the selection again.')
        rows.append(dict(compact_result(result, workspace), choices=selections.get(key, {})))
        for info in result['files']:
            name = info['relative'].casefold()
            current = files.setdefault(name, info)
            if current['path'] != info['path'] and file_digest(*file_stamp(current['path'])) != file_digest(*file_stamp(info['path'])):
                raise ValueError('Selected assets use conflicting bytes at ' + info['relative'] + '. Extract them separately.')
        for item in result['declarations']:
            declarations[(item['kind'], item['name'], item['relative'], item['node']['line'])] = item

    folder = output / ('HIO4-assets-' + uuid4().hex[:12])
    with TemporaryDirectory(prefix='.hio4-extraction-', dir=output) as temp:
        stage = Path(temp) / 'package'
        stage.mkdir()
        for info in files.values():
            relative, _ = game_resource_path(info['relative'])
            target = stage / 'files' / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(info['path'], target)
        nodes = [dict(workspace.describe(item), kind=item['kind'], name=item['name'],
                      declaration=item['node']['key'] + ' = {\n' + render(item['node']['value']) + '\n}')
                 for item in declarations.values()]
        manifest = dict(schema='hio4.asset-extract.v1', source=Path(workspace.source).name,
                        dependency_notes=workspace.dependency_notes,
                        entries=rows, declarations=nodes, files=[workspace.describe(item) for item in files.values()])
        (stage / 'asset-manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), 'utf-8')
        stage.rename(folder)
    return dict(path=str(folder), entries=len(rows), files=len(files),
                partial=sum(row['status'] == 'partial' for row in rows))

