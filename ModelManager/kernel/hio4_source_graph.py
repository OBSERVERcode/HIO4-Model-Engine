"""Effective visual dependency graph and lossless PDX texture relocation."""
import copy
import os
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
import sys
from collections import defaultdict
from functools import cache
import hashlib
import json
import re
import struct
from pathlib import Path
from hio4_source_scan import TOKEN, parse, scalar, walk, fields, attachment_edges
from hio4_source_cache import source_index_cache
from hio4_game_install import valid_game_root
from resource_evidence import hand_alias, model_textures, motion_variant, unique_complete, reviewed_resource


def pdx_records(data):
    if data[:4] != b'@@b@':
        raise ValueError('Unsupported PDX binary header')
    pos = 4
    records = []
    while pos < len(data):
        start = pos
        if data[pos:pos+1] == b'[':
            while data[pos:pos+1] == b'[':
                pos += 1
            pos = data.index(b'\0', pos) + 1
            records.append((start, pos, None, None, None))
            continue
        if data[pos:pos+1] != b'!':
            raise ValueError('Invalid PDX record at ' + str(pos))
        size = data[pos+1]
        prop = data[pos+2:pos+2+size].decode('latin1')
        pos += 2+size
        typ, count = chr(data[pos]), struct.unpack_from('<i', data, pos+1)[0]
        pos += 5
        if count < 0:
            raise ValueError('Negative PDX count')
        length_at = raw = None
        if typ in ('i', 'f'):
            pos += count*4
        elif typ == 's' and count == 1:
            length_at = pos
            size = struct.unpack_from('<i', data, pos)[0]
            pos += 4
            if size < 0:
                raise ValueError('Negative PDX string size')
            raw = data[pos:pos+size]
            pos += size
        else:
            raise ValueError('Unsupported PDX property ' + typ)
        if pos > len(data):
            raise ValueError('PDX data past EOF')
        records.append((start, pos, prop, length_at, raw))
    return records


def texture_names(data):
    return sorted({raw.rstrip(b'\0').decode('latin1') for _, _, _, _, raw in pdx_records(data)
                   if raw is not None and raw.rstrip(b'\0').lower().endswith((b'.dds', b'.tga'))})


def patch_textures(data, mapping):
    before = pdx_records(data)
    out = [data[:4]]
    for start, end, prop, at, raw in before:
        old = raw.rstrip(b'\0').decode('latin1') if raw is not None else None
        if old in mapping:
            value = mapping[old].encode('ascii') + (b'\0' if raw.endswith(b'\0') else b'')
            out.extend((data[start:at], struct.pack('<i', len(value)), value))
        else:
            out.append(data[start:end])
    result = b''.join(out)
    after = pdx_records(result)
    if len(before) != len(after):
        raise ValueError('PDX record count changed')
    for a, b in zip(before, after):
        old = a[4].rstrip(b'\0').decode('latin1') if a[4] is not None else None
        if old not in mapping and data[a[0]:a[1]] != result[b[0]:b[1]]:
            raise ValueError('Non-texture PDX data changed')
    return result


def render(nodes):
    return '\n'.join(node['code'] for node in nodes)


def override(nodes, key, value):
    result = [n for n in nodes if n['key'] != key]
    result.extend(parse(key + ' = ' + json.dumps(value)))
    return result


def merge(parent, child):
    # Named state/locator/attach blocks override only the matching name.
    def identity(n):
        val = n['value']
        return (n['key'], scalar(val, 'name')) if isinstance(val, list) and scalar(val, 'name') else (n['key'],)
    keys = {identity(n) for n in child if n['key'] != 'clone'}
    return [n for n in parent if identity(n) not in keys and n['key'] != 'clone'] + [n for n in child if n['key'] != 'clone']



def iter_source_files(directory, root):
    """Walk conventional resource trees using cached directory-entry metadata."""
    if not directory.is_dir() or not directory.resolve().is_relative_to(root):
        return
    pending = [directory]
    while pending:
        current = pending.pop()
        try:
            with os.scandir(current) as listing:
                entries = sorted(listing, key=lambda entry: entry.name.lower())
        except FileNotFoundError:
            continue
        children = []
        for entry in entries:
            if entry.is_dir(follow_symlinks=False):
                if not (hasattr(entry, 'is_junction') and entry.is_junction()):
                    children.append(Path(entry.path))
            elif entry.is_file():
                path = Path(entry.path)
                if not entry.is_symlink() or path.resolve().is_relative_to(root):
                    yield path
        pending.extend(reversed(children))


@cache
def mesh_texture_names(path, size, modified):
    return texture_names(Path(path).read_bytes())


@cache
def file_digest(path, size, modified):
    return hashlib.sha256(Path(path).read_bytes()).digest()


def file_stamp(path):
    info = Path(path).stat()
    return path, info.st_size, info.st_mtime_ns



def game_resource_path(raw):
    normalized = raw.replace('\\', '/')
    root_relative = bool(re.match(r'^/(?:gfx|interface|sound)/', normalized, re.I))
    if root_relative:
        normalized = normalized[1:]
    if '..' in normalized.split('/') or ':' in normalized or normalized.startswith('/'):
        raise ValueError('Unsafe resource path: '+raw)
    return normalized, root_relative


_SPRITE_DECLARATIONS = {'spritetype', 'frameanimatedspritetype', 'corneredtilespritetype',
                        'maskedshieldtype', 'progressbartype'}
_DECLARATIONS = {'entity', 'pdxmesh', 'animation', 'pdxparticle', 'particle', 'light',
                 'soundeffect', 'sound', 'falloff'} | _SPRITE_DECLARATIONS


def recover_asset_declarations(text):
    """Read balanced declarations from a file with a damaged outer wrapper."""
    history, stack, recovered = [], [], []
    for token in TOKEN.finditer(text):
        word = token.group()
        if word.isspace() or word.startswith('#'):
            continue
        if word == '{':
            key = history[-2] if len(history) == 2 and history[-1].group() == '=' else None
            stack.append(key)
        elif word == '}' and stack:
            key = stack.pop()
            if key and key.group().lower() in _DECLARATIONS:
                try:
                    node = parse(text[key.start():token.end()])[0]
                except (ValueError, IndexError, RecursionError):
                    continue
                node['line'] = text.count('\n', 0, key.start()) + 1
                recovered.append(node)
        history.append(token)
        history = history[-2:]
    return sorted(recovered, key=lambda n: n['line'])


def declaration_signature(nodes):
    return tuple((node['key'], node['op'], declaration_signature(node['value'])
                  if isinstance(node['value'], list) else node['value']) for node in nodes)


def read_declarations(path):
    diagnostic = None
    try:
        text = path.read_text('utf-8-sig')
    except (OSError, UnicodeError) as exc:
        return [], {'file': str(path), 'error': str(exc)}
    try:
        nodes = parse(text)
    except (ValueError, RecursionError) as exc:
        nodes = recover_asset_declarations(text)
        diagnostic = {'file': str(path), 'error': str(exc), 'recovered_declarations': len(nodes)}
    records = []
    for node in walk(nodes):
        kind = (node['key'] or '').lower()
        if kind in _DECLARATIONS and isinstance(node['value'], list) and (name := scalar(node['value'], 'name')):
            if kind=='animation' and not (scalar(node['value'],'file') or scalar(node['value'],'clone')):
                # Named light curves (e.g. "fade") are local to the light.
                continue
            category = 'particle' if kind == 'pdxparticle' else 'spritetype' if kind in _SPRITE_DECLARATIONS else kind
            records.append((category, name, node))
    return records, diagnostic


def parse_declaration_batch(paths, total_bytes):
    # Only actual file-based app/CLI entry points can start Windows spawn workers.
    main = getattr(sys.modules.get('__main__'), '__file__', None)
    workers = min(8, os.cpu_count() or 1, len(paths))
    if (workers >= 2 and len(paths) >= 96 and total_bytes >= 2_000_000 and main and Path(main).is_file()
            and '__main__' in Path(main).read_text('utf-8-sig',errors='ignore')):
        try:
            with ProcessPoolExecutor(max_workers=workers) as executor:
                return list(executor.map(read_declarations, paths, chunksize=3)), workers
        except (OSError, BrokenProcessPool, RuntimeError):
            # Read-only workers leave no output to recover if process startup fails.
            pass
    return [read_declarations(path) for path in paths], 1


class SourceGraph:
    def __init__(self, source, dependencies=(), *, index_path=None, asset_mode=False, track_overrides=False,
                 physical_dependencies=False):
        self.roots = [Path(p).resolve() for p in dependencies] + [Path(source).resolve()]
        # Track the actual installation even if mod dependencies precede it.
        self.game_layers = {n for n, root in enumerate(self.roots) if valid_game_root(root)}
        self.files, self.index, self.errors = {}, {}, []
        self.shadowed_assets = {}
        self.overrides = defaultdict(list)
        self.primary_entities = set()
        self.cache = {}
        self.file_cache = {}
        self.definition_cache = {}
        self.texture_index = defaultdict(list)
        self.mesh_aliases = defaultdict(list)
        self.subpackages = []
        self.resolution_notes = []
        self.mounted_content = []
        for rank, root in enumerate(self.roots):
            if not root.is_dir():
                raise ValueError('Missing source directory: ' + str(root))
            only = root.name.lower() == 'gfx'
            if not only and not (root/'gfx').is_dir():
                self.subpackages.extend(str(p.parent) for p in root.glob('*/gfx') if p.is_dir())
            descriptor = root/'descriptor.mod'
            if descriptor.is_file():
                try:
                    descriptor_fields = parse(descriptor.read_text('utf-8-sig'))
                except (OSError, ValueError, RecursionError) as exc:
                    if not asset_mode:
                        raise
                    self.errors.append({'file': str(descriptor), 'error': str(exc)})
                    descriptor_fields = []
                for mask in fields(descriptor_fields, 'replace_path'):
                    if isinstance(mask, str):
                        prefix = mask.replace('\\', '/').strip('/').lower()
                        if track_overrides:
                            for k,v in self.files.items():
                                if k==prefix or k.startswith(prefix+'/'):
                                    self.overrides[k].append((v,f'replace_path {prefix} · {descriptor}'))
                        self.files = {k:v for k,v in self.files.items() if k != prefix and not k.startswith(prefix+'/')}
            # Installed unpacked game content is a resource source, not proof that a DLC is enabled.
            if not only and (root/'common/units').is_dir():
                for container in ('integrated_dlc','dlc'):
                    for package in sorted((root/container).glob('*')):
                        if not (package/'gfx').is_dir():
                            continue
                        self.mounted_content.append(str(package))
                        for top in ('gfx','interface','sound'):
                            if not package.resolve().is_relative_to(root):continue
                            for p in sorted(iter_source_files(package/top,package)):
                                rel=p.relative_to(package).as_posix()
                                # Fallback only. Root files and explicit higher layers override below.
                                info={'path':str(p),'relative':rel,'layer':rank,'content_package':str(package)}
                                prior=self.files.get(rel.lower())
                                if prior and prior.get('content_package'):
                                    prior.setdefault('alternatives',[]).append(str(p))
                                elif not prior:
                                    self.files[rel.lower()]=info
            for directory in ([root] if only else [root/'gfx', root/'interface', root/'sound']):
                if not directory.is_dir():
                    continue
                for p in iter_source_files(directory, root):
                    rel = ('gfx/' if only else '') + p.relative_to(root).as_posix()
                    key = rel.lower()
                    if rank == len(self.roots) - 1 and key.endswith(('.asset', '.gfx')):
                        previous = self.files.get(key)
                        if previous and previous['layer'] < rank:
                            self.shadowed_assets[key] = previous
                    if track_overrides and key in self.files:
                        self.overrides[key].append((self.files[key],'同路径'))
                    self.files[key] = {'path': str(p), 'relative': rel, 'layer': rank}
        self.index_cache_hits = 0
        self.index_cache_misses = 0
        self.declaration_workers = 0
        assets = []
        for key, info in self.files.items():
            if key.endswith(('.dds', '.tga')):
                self.texture_index[key.rsplit('/', 1)[-1]].append(info)
            if key.endswith(('.asset', '.gfx')) or (asset_mode and key.endswith('.sfx')):
                if physical_dependencies and info['layer']!=len(self.roots)-1:
                    continue
                assets.append(info)
        paths = [Path(info['path']) for info in assets]
        with source_index_cache(index_path) as declarations:
            if declarations:
                results, self.declaration_workers = declarations.read_many(paths, parse_declaration_batch)
                self.index_cache_hits = declarations.hits
                self.index_cache_misses = declarations.misses
            else:
                if paths:
                    total_bytes = sum(path.stat().st_size for path in paths if path.exists())
                    results, self.declaration_workers = parse_declaration_batch(paths, total_bytes)
                else:
                    results = []
        for info, (records, diagnostic) in zip(assets, results):
            if diagnostic:
                self.errors.append(diagnostic)
            for kind, name, node in records:
                self.index.setdefault((kind, name), []).append(dict(info, kind=kind, name=name, node=node))
                if kind == 'entity' and info['layer'] == len(self.roots) - 1:
                    self.primary_entities.add(name)

        for (kind, _), definitions in self.index.items():
            if kind != 'pdxmesh':
                continue
            highest = max(item['layer'] for item in definitions)
            for item in definitions:
                physical = scalar(item['node']['value'], 'file')
                if physical and item['layer'] == highest:
                    self.mesh_aliases[Path(physical.replace('\\', '/')).stem].append(item)

    def mesh_alias_candidates(self, name):
        return self.mesh_aliases.get(name, [])

    def definition(self, kind, name):
        key = (kind, name)
        if key not in self.definition_cache:
            self.definition_cache[key] = self._definition(kind, name)
        return self.definition_cache[key]

    def _definition(self, kind, name):
        records = self.index.get((kind,name), [])
        if not records and kind=='entity':
            original=hand_alias(self,name)
            method='attachment_pose'
            if not original:
                original=reviewed_resource(self,kind,name,[])
                method='source_review'
            if original:
                note=dict(kind=method,requested=name,declared=original['name'],file=original['path'])
                if note not in self.resolution_notes:self.resolution_notes.append(note)
                return dict(original,name=name,reference_repair=note)
        if not records and kind == 'pdxmesh':
            # Some source entities use the exact physical filename stem instead of the declared mesh key.
            candidates = self.mesh_alias_candidates(name)
            unique={(d['name'], declaration_signature(d['node']['value'])):d for d in candidates}
            if len(unique)==1:
                original=next(iter(unique.values()))
                self.check_content_collision(original)
                note={'kind':'mesh_filename_alias','requested':name,'declared':original['name'],'file':original['path']}
                if note not in self.resolution_notes:self.resolution_notes.append(note)
                return dict(original,name=name,reference_repair=note)
        if not records:
            raise ValueError('Missing definition: '+kind+' '+name)
        rank = max(r['layer'] for r in records)
        chosen = [r for r in records if r['layer']==rank]
        if len(chosen) > 1:
            overlays = [r for r in chosen if scalar(r['node']['value'], 'clone') == name]
            # An explicit self-clone can extend a unique original of the same name.
            if overlays and len({declaration_signature(r['node']['value']) for r in overlays}) == 1:
                self.self_clone_base(kind, name, overlays[-1])
                chosen = overlays
            elif len({declaration_signature(r['node']['value']) for r in chosen}) > 1:
                motion=motion_variant(self,chosen) if kind=='pdxmesh' else None
                method='animation_coverage'
                if kind=='entity':
                    motion=unique_complete(self,name,chosen)
                    method='unique_complete'
                if not motion and kind in ('pdxmesh','entity'):
                    motion=reviewed_resource(self,kind,name,chosen)
                    method='source_review'
                if motion:
                    self.check_content_collision(motion)
                    note=dict(kind=method,requested=name,declared=name,
                              file=motion['path'],line=motion['node']['line'])
                    if note not in self.resolution_notes:self.resolution_notes.append(note)
                    return dict(motion,reference_repair=note)
                if kind not in ('particle', 'soundeffect', 'light') or rank != 0:
                    raise ValueError('Ambiguous definition: '+kind+' '+name)
                # The game itself still provides this effect. Its tokens are never copied or renamed.
        self.check_content_collision(chosen[-1])
        return chosen[-1]

    @staticmethod
    def check_content_collision(info):
        alternatives=info.get('alternatives',[])
        if alternatives and len({file_digest(*file_stamp(p)) for p in [info['path']]+alternatives})>1:
            raise ValueError('Ambiguous installed content path: '+info['relative'])

    def self_clone_base(self, kind, name, overlay):
        candidates = [d for d in self.index.get((kind, name), [])
                      if (d['layer'], d['relative'].lower(), d['node']['line'])
                      < (overlay['layer'], overlay['relative'].lower(), overlay['node']['line'])
                      and scalar(d['node']['value'], 'clone') != name]
        if not candidates:
            raise ValueError('Clone cycle: '+name)
        rank = max(d['layer'] for d in candidates)
        bases = [d for d in candidates if d['layer'] == rank]
        if len({declaration_signature(d['node']['value']) for d in bases}) != 1:
            raise ValueError('Ambiguous self-clone base: '+kind+' '+name)
        self.check_content_collision(bases[-1])
        return bases[-1]

    def effective(self, kind, name, stack=()):
        return copy.deepcopy(self.effective_view(kind, name, stack))

    def effective_view(self, kind, name, stack=()):
        key = (kind,name)
        if key in stack:
            raise ValueError('Clone cycle: '+name)
        if key in self.cache:
            return self.cache[key]
        definition = self.definition(kind,name)
        nodes = definition['node']['value']
        parent = scalar(nodes, 'clone')
        if parent == name:
            original = self.self_clone_base(kind, name, definition)
            original_nodes = original['node']['value']
            original_parent = scalar(original_nodes, 'clone')
            if original_parent:
                original_nodes = merge(self.effective_view(kind, original_parent, stack+(key,))['nodes'], original_nodes)
            nodes = merge(original_nodes, nodes)
        elif parent:
            inherited = self.effective_view(kind,parent,stack+(key,))
            nodes = merge(inherited['nodes'], nodes)
        result = dict(definition, nodes=nodes)
        self.cache[key] = result
        return result

    def file(self, raw, context=None):
        lookup = (raw, context)
        if lookup in self.file_cache:
            return self.file_cache[lookup]
        raw, root_relative = game_resource_path(raw)
        if root_relative:
            context = None
        keys = [raw]
        if context and not re.match(r'^(?:gfx|interface|sound)/', raw, re.I):
            keys.insert(0, str(Path(context).parent / raw).replace('\\', '/'))
        for key in keys:
            if key.lower() in self.files:
                found = self.files[key.lower()]
                self.check_content_collision(found)
                self.file_cache[lookup] = found
                return found
        if '/' not in raw and raw.lower().endswith(('.dds','.tga')):
            candidates = model_textures(self.texture_index.get(raw.lower(), []),context)
            if candidates and len({file_digest(*file_stamp(v['path'])) for v in candidates}) == 1:
                chosen = min(candidates, key=lambda v: (-v['layer'], v['relative']))
                self.check_content_collision(chosen)
                note = {'kind':'texture_basename','requested':raw,'context':context,'resolved':chosen['path']}
                if note not in self.resolution_notes:
                    self.resolution_notes.append(note)
                self.file_cache[lookup] = chosen
                return chosen
            if candidates:
                raise ValueError('Ambiguous texture basename: '+raw)
        raise ValueError('Missing file: '+raw+' (context '+str(context)+')')

    def resolve(self, entry, *, include_declarations=True, reference_only=False):
        name = entry['entity']
        result = {'entity': name, 'declarations': [], 'files': [], 'runtime_dependencies': [],
                  'unresolved': [], 'subpackages': self.subpackages, 'mode':entry.get('mode','base')}
        seen, active, physical = set(), set(), {}
        def add_file(raw, context, settings=()):
            info = self.file(raw,context)
            physical[info['path']] = info
            if info['path'].lower().endswith('.mesh'):
                if reference_only and settings:
                    # Only an unambiguous material override replaces an embedded texture.
                    from hio4_asset_resources import mesh_images, overridden_images
                    images,slots=mesh_images(*file_stamp(info['path']))
                    skip=overridden_images(slots,settings)
                    textures={raw for slot,ch,raw in images if (slot,ch) not in skip}
                else:
                    textures=mesh_texture_names(*file_stamp(info['path']))
                for tex in sorted(textures):
                    add_file(tex,info['relative'])
            return info
        def visit(kind,symbol):
            key = (kind,symbol)
            if key in active:
                raise ValueError('Reference cycle: '+symbol)
            if key in seen:
                return
            seen.add(key);active.add(key)
            d = self.effective(kind,symbol) if include_declarations else self.effective_view(kind,symbol)
            nodes = d['nodes']
            if kind == 'entity' and symbol == name and entry.get('mesh'):
                nodes = override(nodes,'pdxmesh',entry['mesh'])
            if include_declarations:
                d['nodes'] = nodes
                d['code'] = kind+' = {\n'+render(nodes)+'\n}'
                result['declarations'].append(d)
            context = d['relative']
            meshfile = None
            if kind == 'pdxmesh':
                meshfile = scalar(nodes,'file')
                if meshfile:
                    settings=[n['value'] for n in nodes if (n['key'] or '').lower()=='meshsettings' and isinstance(n['value'],list)]
                    context = add_file(meshfile,d['relative'],settings)['relative']
            for node in walk(nodes):
                field, val = (node['key'] or '').lower(),node['value']
                if isinstance(val,str):
                    if field == 'pdxmesh':
                        visit('pdxmesh',val)
                    elif field in ('file','texturefile','texture_diffuse','texture_normal','texture_specular'):
                        if field != 'file' or val != meshfile:
                            add_file(val,context if field != 'file' else d['relative'])
                    elif field in ('particle','soundeffect','light') and val:
                        external = self.definition(field,val)
                        # A plugin references existing definitions in the loaded Mod. Standalone copies still need an exporter.
                        if external['layer'] != 0 and not reference_only:
                            raise ValueError('Non-vanilla effect needs dedicated exporter: '+val)
                        result['runtime_dependencies'].append({'kind':field,'name':val,'file':external['path']})
                elif field == 'animation' and kind == 'pdxmesh':
                    ref = scalar(val,'type')
                    if ref: visit('animation',ref)
                elif field == 'attach':
                    for _,_,target in attachment_edges(val):
                        visit('entity',target)
            active.remove(key)
        try:
            visit('entity',name)
        except (ValueError,IndexError,struct.error) as exc:
            result['unresolved'].append(str(exc))
        result['files'] = list(physical.values())
        result['status'] = 'blocked' if result['unresolved'] else 'resolved'
        return result


def resolve_sources(source, dependencies, entries):
    graph = SourceGraph(source,dependencies)
    return {'schema':'hio4.source-resolve.v2', 'subpackages':graph.subpackages,
            'parse_errors':graph.errors, 'results':[graph.resolve(e) for e in entries],
            'mounted_content':graph.mounted_content,'resolution_notes':graph.resolution_notes}
