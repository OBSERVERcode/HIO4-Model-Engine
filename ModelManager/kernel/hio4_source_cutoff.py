"""Replace proven old registrations with scoped file overlays, without referencing the new pack."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re

from hio4_source_entries import COUNTRY_FILE
from hio4_source_graph import iter_source_files
from hio4_source_relinks import MAP_EVIDENCE, host_mod_name
from hio4_source_scan import fields, parse, scalar, walk


def as_token(value):
    if isinstance(value, str):
        return value if value.endswith('_entity') else value + '_entity'
    return None


def entity_nodes(nodes):
    return (node for node in walk(nodes) if node['key'] == 'entity' and isinstance(node['value'], list))


def entity_references(node):
    for field in walk(node['value']):
        if field['key'] == 'clone' and isinstance(field['value'], str):
            yield field
        elif field['key'] == 'attach' and isinstance(field['value'], list):
            for slot in field['value']:
                if slot['key'] != 'name' and isinstance(slot['value'], str):
                    yield slot


def history_designs(nodes):
    for node in nodes:
        key = node['key'] or ''
        if not isinstance(node['value'], list):
            continue
        if key == 'create_equipment_variant':
            yield node
        elif key in ('if', 'else_if', 'else', 'hidden_effect') or re.fullmatch(r'\d+\.\d+\.\d+', key):
            yield from history_designs(node['value'])


def span_edit(text, edits):
    cursor = len(text)
    chunks = []
    for (start, end), value in sorted(edits.items(), reverse=True):
        if not 0 <= start <= end <= cursor:
            raise ValueError('停用补丁存在重叠或越界的源文件字段')
        chunks.extend((text[end:cursor], value))
        cursor = start
    chunks.append(text[:cursor])
    return ''.join(reversed(chunks))


class SourceCutoff:
    def __init__(self, graph, models):
        self.graph = graph
        self.root = graph.roots[-1]
        self.rank = len(graph.roots) - 1
        self.targets = defaultdict(lambda: defaultdict(set))
        self.active = set()
        self.protected = set()
        self.removed = []
        self.retained = []
        self.edits = defaultdict(dict)
        self.parsed = {}
        self.encodings = {}
        self.foreign_pools = []
        self.private = {}
        self.private_blocks = []
        self.host = host_mod_name(self.root)
        self.visual_levels = defaultdict(set)
        for name, tag, positions, inventory in models:
            self.targets[name][tag].update(archetype for archetype, _ in positions)
            physical = name.removesuffix('_entity').removeprefix(tag + '_')
            for archetype, sprite in positions:
                level = physical.removeprefix(sprite + '_')
                if physical != level and level.isdecimal():
                    self.visual_levels[level].add((name, archetype, sprite))
            if any(item.get('kind') in MAP_EVIDENCE
                   and (item.get('country') or 'GEN') == tag
                   for item in inventory.get('memberships', ())):
                self.active.add(name)
        self.owned = {}
        for name in self.targets:
            records = [row for row in self.graph.index.get(('entity', name), ())
                       if row['layer'] == self.rank and Path(row['path']) == self.root / row['relative']]
            if len(records) == 1:
                self.owned[name] = records[0]
            elif records:
                self.keep(name, 'ambiguous_entity', records[0]['relative'])
        literals = {name for entity in self.targets for name in (entity, entity.removesuffix('_entity'))}
        pattern = '|'.join(re.escape(name) for name in sorted(literals, key=lambda s: (-len(s), s)))
        self.literal = re.compile(r'(?<![\w])(?:' + pattern + r')(?![\w])')
        self.level_field = re.compile(r'\bvisual_level\s*=\s*(\d+)\b')

    def read(self, path, raw=None):
        path = Path(path)
        if path not in self.parsed:
            if raw is None:
                raw = path.read_bytes()
            encoding = 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
            text = raw.decode(encoding)
            self.parsed[path] = text, parse(text, spans=True)
            self.encodings[path] = encoding
        return self.parsed[path]

    def keep(self, name, reason, file=None, line=None):
        self.protected.add(name)
        self.retained.append(dict(entity=name, reason=reason, file=file, line=line))

    def edit(self, path, node, value, *, whole=False):
        offset = (node['start'] if whole else node['value_start'], node['end'])
        edits = self.edits[Path(path)]
        if offset in edits and edits[offset] != value:
            raise ValueError(f'原模型字段存在冲突：{path}:{node["line"]}')
        edits[offset] = value

    def matches(self, name, tag, equipment):
        if not isinstance(equipment, str):
            return False
        tag = 'GEN' if tag == 'default' else tag
        family = re.sub(r'_\d+$', '', equipment)
        return any(archetype in (equipment, family) for archetype in self.targets[name].get(tag, ()))

    def scan_pools(self):
        for info in self.graph.files.values():
            relative = info['relative']
            if '/graphic_db/' not in relative.lower() or not relative.lower().endswith('.txt'):
                continue
            path = Path(info['path'])
            raw = path.read_bytes()
            text = raw.decode('utf-8-sig', errors='replace')
            mentioned = {as_token(match.group()) for match in self.literal.finditer(text)}
            if not mentioned:
                continue
            try:
                _, nodes = self.read(path, raw)
            except (ValueError, UnicodeError, RecursionError):
                for name in sorted(mentioned):
                    self.keep(name, 'unparsed_pool', relative)
                continue
            host_file = info['layer'] == self.rank and path == self.root / relative
            for country in nodes:
                if not isinstance(country['value'], list):
                    continue
                tag = country['key']
                for equipment in country['value']:
                    if not isinstance(equipment['value'], list):
                        continue
                    for pool in walk(equipment['value']):
                        if pool['key'] != 'models' or not isinstance(pool['value'], list):
                            continue
                        for model in pool['value']:
                            name = model['value']
                            if model['key'] is not None or not isinstance(name, str) or name not in self.targets:
                                continue
                            if not host_file:
                                self.keep(name, 'dependency_pool', relative, model['line'])
                            elif self.matches(name, tag, equipment['key']):
                                self.edit(path, model, '')
                                self.active.add(name)
                                self.removed.append(dict(entity=name, kind='graphic_db.models', file=relative,
                                                         line=model['line'], country=tag, equipment=equipment['key']))
                            elif re.fullmatch(r'[A-Z0-9]{3}', tag or '') and tag not in self.targets[name] and 'GEN' not in self.targets[name]:
                                self.foreign_pools.append((name, path, model))
                            else:
                                self.keep(name, 'other_pool_scope', relative, model['line'])

    def scan_scripts(self):
        for folder in ('common', 'events', 'history', 'interface', 'map'):
            for path in iter_source_files(self.root / folder, self.root):
                if path.suffix.lower() not in ('.txt', '.gui', '.gfx', '.asset'):
                    continue
                raw = path.read_bytes()
                text = raw.decode('utf-8-sig', errors='replace')
                mentioned = {as_token(match.group()) for match in self.literal.finditer(text)}
                relative = path.relative_to(self.root).as_posix()
                equipment_file = relative.lower().startswith('common/units/equipment/')
                level_matches = (set(self.level_field.findall(text)) & self.visual_levels.keys()
                                 if equipment_file and self.visual_levels else set())
                if not mentioned and not level_matches:
                    continue
                try:
                    _, nodes = self.read(path, raw)
                except (ValueError, UnicodeError, RecursionError):
                    mentioned.update(name for level in level_matches for name, _, _ in self.visual_levels[level])
                    for name in sorted(mentioned):
                        self.keep(name, 'unparsed_script', relative)
                    continue
                if level_matches:
                    self.scan_visual_levels(nodes, relative)
                country = COUNTRY_FILE.match(path.name) if relative.startswith(('history/countries/', 'history/units/')) else None
                tag = country[1] if country else None
                handled = set()
                if tag:
                    for effect in history_designs(nodes):
                        equipment = scalar(effect['value'], 'type')
                        for model in effect['value']:
                            name = as_token(model['value'])
                            if model['key'] != 'model' or name not in self.targets or not self.matches(name, tag, equipment):
                                continue
                            self.edit(path, model, '', whole=True)
                            handled.add(model['start'])
                            self.active.add(name)
                            self.removed.append(dict(entity=name, kind='create_equipment_variant.model', file=relative,
                                                     line=model['line'], country=tag, equipment=equipment))
                for node in walk(nodes):
                    name = as_token(node['value'])
                    if name in self.targets and node['start'] not in handled:
                        self.keep(name, 'script_reference', relative, node['line'])

    def scan_visual_levels(self, nodes, relative):
        for wrapper in nodes:
            if wrapper['key'] not in ('equipments', 'duplicate_archetypes') or not isinstance(wrapper['value'], list):
                continue
            for equipment in wrapper['value']:
                body = equipment['value']
                if not isinstance(body, list):
                    continue
                level = scalar(body, 'visual_level')
                for name, archetype, sprite in sorted(self.visual_levels.get(level, ())):
                    if (scalar(body, 'sprite') == sprite or scalar(body, 'archetype') == archetype
                            or equipment['key'] == archetype):
                        self.keep(name, 'visual_level_equipment', relative, equipment['line'])

    def stock(self, name, owned):
        lower = self.graph.shadowed_assets.get(owned['relative'].lower())
        if lower is None:
            return ''
        if lower.get('alternatives'):
            raise ValueError('同一虚拟路径有多个 DLC 下层文件')
        _, nodes = self.read(lower['path'])
        return '\n'.join(node['code'] for node in entity_nodes(nodes) if scalar(node['value'], 'name') == name)

    def private_entity(self, name, cut):
        if name not in self.private:
            owned, node, _ = cut[name]
            identity = hashlib.blake2s(f'{self.host}:{owned["relative"]}:{name}'.encode(), digest_size=8).hexdigest()
            private = f'hio4_preserved_{identity}_entity'
            self.private[name] = private
            fields_to_change = [(field, private) for field in node['value'] if field['key'] == 'name']
            for field in entity_references(node):
                if field['value'] in cut and (field['key'] != 'clone' or field['value'] != name):
                    fields_to_change.append((field, self.private_entity(field['value'], cut)))
            edits = {(field['value_start'] - node['start'], field['end'] - node['start']): json.dumps(value)
                     for field, value in fields_to_change}
            self.private_blocks.append(span_edit(node['code'], edits))
        return self.private[name]

    def asset_users(self):
        users = {}
        for failure in self.graph.errors:
            path = Path(failure['file'])
            if not path.is_relative_to(self.root):
                continue
            if not path.is_file():
                continue
            text = path.read_bytes().decode('utf-8-sig', errors='replace')
            for name in sorted({as_token(match.group()) for match in self.literal.finditer(text)}):
                self.keep(name, 'unparsed_asset_reference', path.relative_to(self.root).as_posix())
        for (kind, name), declarations in self.graph.index.items():
            if kind != 'entity':
                continue
            for declaration in declarations:
                refs = {field['value'] for field in entity_references(declaration['node'])
                        if field['value'] in self.targets}
                if not refs:
                    continue
                path = Path(declaration['path'])
                if declaration['layer'] == self.rank and path == self.root / declaration['relative']:
                    users.setdefault(path, set()).add(name)
                else:
                    for target in sorted(refs):
                        self.keep(target, 'dependency_entity_reference', declaration['relative'], declaration['node']['line'])
        return users

    def cutoff_entities(self):
        users = self.asset_users()
        cut = {}
        for name in sorted(self.targets):
            if name not in self.active:
                self.keep(name, 'no_matching_registration')
            elif name not in self.owned:
                self.keep(name, 'entity_outside_source')
            if name in self.protected:
                continue
            owned = self.owned[name]
            path = Path(owned['path'])
            try:
                _, nodes = self.read(path)
                node, = [node for node in entity_nodes(nodes) if node['line'] == owned['node']['line']
                         and scalar(node['value'], 'name') == name]
                fallback = self.stock(name, owned)
            except (ValueError, UnicodeError, OSError, RecursionError):
                self.keep(name, 'unverified_entity_overlay', owned['relative'])
                continue
            cut[name] = (owned, node, fallback)
            self.edit(path, node, fallback, whole=True)
            self.removed.append(dict(entity=name, kind='entity', file=owned['relative'], line=node['line'],
                                     restored_same_path=bool(fallback)))
        for path, names in users.items():
            _, nodes = self.read(path)
            for node in entity_nodes(nodes):
                owner = scalar(node['value'], 'name')
                if owner not in names or owner in cut:
                    continue
                for field in entity_references(node):
                    target = field['value']
                    if target in cut:
                        self.edit(path, field, json.dumps(self.private_entity(target, cut)))
        for name, path, node in self.foreign_pools:
            if name in cut:
                self.edit(path, node, self.private_entity(name, cut))

    def outputs(self):
        if not self.host:
            for name in self.targets:
                self.keep(name, 'missing_mod_descriptor')
            return {}
        self.scan_pools()
        self.scan_scripts()
        self.cutoff_entities()
        outputs = {}
        for path, edits in self.edits.items():
            original, _ = self.read(path)
            text = span_edit(original, edits)
            parse(text)
            outputs[path.relative_to(self.root).as_posix()] = text.encode(self.encodings[path])
        if self.private_blocks:
            private = '\n\n'.join(self.private_blocks) + '\n'
            parse(private)
            stamp = hashlib.blake2s(self.host.encode(), digest_size=8).hexdigest()
            outputs[f'gfx/entities/zz_hio4_preserved_{stamp}.asset'] = private.encode('utf-8')
        return outputs

    def host_dependencies(self):
        descriptor = parse((self.root / 'descriptor.mod').read_text('utf-8-sig'))
        return [self.host, *(name for block in fields(descriptor, 'dependencies') if isinstance(block, list)
                             for item in block if isinstance(name := item['value'], str))]


def write_source_cutoffs(stage, ownership, jobs):
    hosts, used_paths, reports = set(), set(), []
    for graph, models in jobs:
        cutoff = SourceCutoff(graph, models)
        outputs = cutoff.outputs()
        reports.append(dict(source=str(cutoff.root), host=cutoff.host, removed=cutoff.removed,
                            retained=cutoff.retained, private_source_entities=cutoff.private))
        if not outputs:
            continue
        hosts.update(cutoff.host_dependencies())
        for relative, data in sorted(outputs.items()):
            target = stage / relative
            if target.exists() or relative.casefold() in used_paths:
                raise ValueError(f'多个来源的停用补丁占用同一路径：{relative}')
            used_paths.add(relative.casefold())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            ownership[relative] = hashlib.sha256(data).hexdigest()
    return sorted(hosts), reports
