"""Discover data for the shared named generator from installed equipment scripts."""
from collections import defaultdict
from pathlib import Path
import re

from hio4_source_graph import iter_source_files
from hio4_source_scan import fields, parse, scalar, walk


KEY = re.compile(r'[A-Za-z][A-Za-z0-9_]*\Z')


def blocks(nodes, key):
    return [value for value in fields(nodes, key) if isinstance(value, list)]


def descriptor_dependencies(equipment_bindings, extra=()):
    names = set(extra)
    names.update(name for binding in equipment_bindings for name in binding.get('template', {}).get('dependencies', []))
    if any(not isinstance(name, str) or not name or any(char in name for char in '"\\\r\n') for name in names):
        raise ValueError('定位的宿主 Mod 名称无效')
    return 'dependencies = { ' + ' '.join(f'"{name}"' for name in sorted(names)) + ' }\n' if names else ''


def source_roots(state, extra=()):
    candidates = [state['project'].get('game_root')]
    candidates.extend(source.get('root_path') for source in state['sources'])
    candidates.extend(extra)
    return list(dict.fromkeys(Path(path).resolve() for path in candidates if path and (Path(path) / 'common/units').is_dir()))


class NamedRouteDiscovery:
    def __init__(self, roots):
        self.equipment = defaultdict(list)
        self.sprites = defaultdict(list)
        self.modules = defaultdict(list)
        self.dependencies = {}
        self.parse_errors = []
        active = {}
        for root in dict.fromkeys(Path(path).resolve() for path in roots if path):
            descriptor = root / 'descriptor.mod'
            metadata = parse(descriptor.read_text('utf-8-sig')) if descriptor.is_file() else []
            self.dependencies[root] = scalar(metadata, 'name')
            masks = [item.replace('\\', '/').strip('/').lower() for item in fields(metadata, 'replace_path') if isinstance(item, str)]
            active = {rel: record for rel, record in active.items()
                      if not any(rel == mask or rel.startswith(mask + '/') for mask in masks)}
            for path in iter_source_files(root / 'common/units', root):
                if path.suffix.lower() == '.txt':
                    active[path.relative_to(root).as_posix().lower()] = (root, path)

        # Read module definitions only if a discovered chassis actually has slots.
        self.module_files = []
        for rel, (root, path) in active.items():
            if rel.startswith('common/units/equipment/modules/'):
                self.module_files.append((root, path))
                continue
            for wrapper in self._nodes(path):
                for node in wrapper['value']:
                    key, data = node['key'], node['value']
                    if not key or not isinstance(data, list):
                        continue
                    if wrapper['key'] in ('equipments', 'duplicate_archetypes'):
                        self.equipment[key].append((data, root, path, node['line'], wrapper['key']))
                    if wrapper['key'] == 'sub_units':
                        sprite = scalar(data, 'sprite')
                        if not sprite:
                            continue
                        for need in blocks(data, 'need'):
                            for entry in need:
                                if entry['key'] and entry['value'] not in ('0', '0.0'):
                                    self.sprites[entry['key']].append((sprite, root, path, node['line']))

    def _nodes(self, path):
        try:
            text = path.read_text('utf-8-sig')
        except (OSError, UnicodeError):
            self.parse_errors.append((path, None))
            return []
        try:
            return [node for node in parse(text) if isinstance(node['value'], list)]
        except (ValueError, RecursionError):
            self.parse_errors.append((path, text))
            return []

    def _load_modules(self):
        for root, path in self.module_files:
            for wrapper in self._nodes(path):
                if wrapper['key'] != 'equipment_modules':
                    continue
                for node in wrapper['value']:
                    if node['key'] and isinstance(node['value'], list) and (category := scalar(node['value'], 'category')):
                        self.modules[node['key']].append((category, root))
        self.module_files = []

    def family_for(self, key):
        definitions = self.equipment.get(key, ())
        if len(definitions) != 1 or definitions[0][4] != 'equipments':
            return None
        data = definitions[0][0]
        return key if scalar(data, 'is_archetype') == 'yes' else scalar(data, 'archetype')

    def _variant_defaults(self, parent, root):
        observed = defaultdict(set)
        for folder in ('history/countries', 'events', 'common/scripted_effects', 'common/on_actions'):
            for path in iter_source_files(root / folder, root):
                if path.suffix.lower() != '.txt':
                    continue
                text = path.read_text('utf-8-sig', errors='replace')
                if parent not in text or 'create_equipment_variant' not in text:
                    continue
                for node in walk(self._nodes(path)):
                    data = node['value']
                    if node['key'] != 'create_equipment_variant' or not isinstance(data, list) or scalar(data, 'type') != parent:
                        continue
                    for block in blocks(data, 'modules'):
                        for module in block:
                            if module['key']:
                                observed[module['key']].add(module['value'] if isinstance(module['value'], str) else None)
        return {key: next(iter(values)) for key, values in observed.items() if len(values) == 1}

    def discover(self, archetype, parent=None, sprite=None, overrides=None):
        report = dict(archetype=archetype)

        def pending(message):
            return {**report, 'issue': message}

        if self.family_for(archetype) != archetype:
            return pending('需要唯一且明确的装备族定义')
        if any(text and re.search(r'\b' + re.escape(archetype) + r'\s*=', text) for _, text in self.parse_errors):
            return pending('存在引用此定位但无法解析的定义文件')
        family = self.equipment[archetype][0]
        concrete = {key: record[0] for key, record in self.equipment.items()
                    if key != archetype and self.family_for(key) == archetype}
        report['equipment_types'] = sorted([archetype, *concrete])
        first = [key for key, record in concrete.items() if not scalar(record[0], 'parent')]
        if not parent and len(first) == 1:
            parent = first[0]
        if parent not in concrete:
            report['parent_candidates'] = sorted(concrete)
            return pending('请选择一个有明确定义的父型号')
        report['parent'] = parent
        inherited = [concrete[parent]]
        lineage = {parent}
        while ancestor := scalar(inherited[-1][0], 'parent'):
            if ancestor == archetype:
                break
            if ancestor in lineage or ancestor not in concrete:
                return pending('父型号的继承链有冲突或缺失')
            lineage.add(ancestor)
            inherited.append(concrete[ancestor])
        inherited.append(family)
        sprite_records = self.sprites.get(archetype, []) + self.sprites.get(parent, [])
        sprite_records += [(value, root, path, line) for data, root, path, line, _ in inherited
                           if (value := scalar(data, 'sprite'))]
        names = sorted({record[0] for record in sprite_records})
        if not sprite and len(names) == 1:
            sprite = names[0]
        if sprite not in names:
            report['sprite_candidates'] = names
            return pending('需要从单位或装备定义确认唯一的 sprite')
        report['sprite'] = sprite
        slot_nodes = next((block for data, *_ in inherited for block in blocks(data, 'module_slots')), [])
        slots = {node['key']: node['value'] for node in slot_nodes if node['key'] and isinstance(node['value'], list)}
        defaults = {}
        for data, *_ in reversed(inherited):
            for block in blocks(data, 'default_modules'):
                defaults.update({node['key']: node['value'] for node in block if node['key'] and isinstance(node['value'], str)})
        if slots:
            self._load_modules()
        if any(scalar(data, 'required') == 'yes' and defaults.get(slot, 'empty') == 'empty'
               and slot not in (overrides or {}) for slot, data in slots.items()):
            defaults = {**self._variant_defaults(parent, concrete[parent][1]),
                        **{key: value for key, value in defaults.items() if value != 'empty'}}
        overrides = overrides or {}
        if overrides.keys() - slots.keys():
            return pending('手动模块包含未声明的槽位')
        modules, missing, module_roots = {}, {}, set()
        for slot, definition in slots.items():
            required = scalar(definition, 'required') == 'yes'
            picked = overrides.get(slot, defaults.get(slot, 'empty'))
            allowed = {item['value'] for block in blocks(definition, 'allowed_module_categories')
                       for item in block if item['key'] is None and isinstance(item['value'], str)}
            candidates = sorted(key for key, refs in self.modules.items() if len(refs) == 1 and refs[0][0] in allowed)
            if picked == 'empty' and not required:
                continue
            if picked not in candidates:
                if not required and slot not in overrides:
                    continue
                missing[slot] = candidates
                continue
            modules[slot] = picked
            module_roots.add(self.modules[picked][0][1])
        report['module_candidates'] = missing
        if missing:
            return pending('请确认模块槽位：' + '、'.join(missing))
        used = {record[1] for record in inherited} | module_roots | {r[1] for r in sprite_records if r[0] == sprite}
        report.update(modules=modules, module_slots=bool(slots),
                      dependencies=sorted({self.dependencies[root] for root in used if self.dependencies[root]}),
                      evidence=[{'path': str(record[2]), 'line': record[3]} for record in inherited]
                      + [{'path': str(record[2]), 'line': record[3]} for record in sprite_records if record[0] == sprite])
        return report
