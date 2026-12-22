"""Read-only source discovery. Preserve declarations; never infer gameplay from IDs."""
from __future__ import annotations
import argparse
import bisect
import json
import re
from pathlib import Path

TOKEN = re.compile(r'\s+|\#[^\n]*|"(?:\\.|[^"\\])*"|[{}]|[!<>=?]+|[^\s{}=!<>?#"]+')


def parse(text, *, spans=False):
    newlines = [m.start() for m in re.finditer('\n', text)]
    tokens = []
    end = 0
    for match in TOKEN.finditer(text):
        if match.start() != end:
            raise ValueError('unrecognized token or unterminated string')
        end = match.end()
        if not match.group().isspace() and not match.group().startswith('#'):
            tokens.append((match.group(), match.start(), match.end()))
    if end != len(text):
        raise ValueError('unrecognized token or unterminated string')
    pos = 0

    def value(raw):
        return raw[1:-1].replace('\\"', '"') if raw.startswith('"') else raw

    def group(nested=False):
        nonlocal pos
        result = []
        while pos < len(tokens):
            raw, start, end = tokens[pos]
            value_start = start
            if raw == '}':
                if not nested:
                    raise ValueError('unexpected closing brace')
                pos += 1
                return result
            pos += 1
            key, op, val = None, None, value(raw)
            if pos < len(tokens) and re.fullmatch(r'[!<>=?]+', tokens[pos][0]):
                key, op = val, tokens[pos][0]
                pos += 1
                if pos >= len(tokens) or tokens[pos][0] == '}':
                    raise ValueError('missing assignment value')
                raw, value_start, end = tokens[pos]
                pos += 1
                val = value(raw)
            if raw == '{':
                val = group(True)
                end = tokens[pos - 1][2]
            node = {'key': key, 'op': op, 'value': val,
                    'line': bisect.bisect_left(newlines, start) + 1, 'code': text[start:end]}
            if spans:
                node.update(start=start, end=end, value_start=value_start)
            result.append(node)
        if nested:
            raise ValueError('unclosed block')
        return result
    return group()


def walk(nodes):
    for node in nodes:
        yield node
        if isinstance(node['value'], list):
            yield from walk(node['value'])


def fields(nodes, key):
    return [n['value'] for n in nodes if (n['key'] or '').lower() == key.lower()]


def scalar(nodes, key):
    return next((v for v in fields(nodes, key) if isinstance(v, str)), None)


def attachment_edges(block):
    """One (slot, joint, child entity) per declared attach binding."""
    slot=scalar(block,'name')
    for item in block:
        joint=item['key']
        if joint and joint.lower()!='name' and isinstance(item['value'],str):
            yield slot,joint,item['value']


def scan_source(source_path, dependency_roots=None):
    source = Path(source_path).resolve()
    if not source.is_dir():
        raise ValueError('来源目录不存在')
    gfx_only = source.name.lower() == 'gfx'
    roots = [(Path(p).resolve(), False) for p in dependency_roots or []] + [(source, gfx_only)]
    report = {'schema': 'hio4.source-scan.v1', 'source': str(source),
              'mode': 'gfx_only' if gfx_only else 'mod_root',
              'diagnostics': [], 'pools': [], 'candidates': [], 'definitions': [], 'localisation': [],
              'limitations': ['静态识别不代表局内通过。',
                 '不模拟 DLC 压缩包、脚本运行条件或重复符号的引擎取舍；依赖目录需显式提供。',
                 'mesh 内嵌贴图只列邻近候选，不将文件名猜测当作确定引用。']}
    report['subpackages'] = [str(p.parent) for p in sorted(source.glob('*/gfx')) if p.is_dir()] if not gfx_only else []
    if report['subpackages'] and not (source/'gfx').is_dir():
        report['diagnostics'].append({'file':str(source), 'error':'请选择下列子包，或将它们作为显式依赖传入 source_resolve；不能把分组目录当作 Mod 根目录。'})
    index = {}
    files = {}
    primary_entities = set()
    masks = []
    for rank, (root, only) in enumerate(roots):
        if not root.is_dir():
            raise ValueError('依赖目录不存在：' + str(root))
        descriptor = root / 'descriptor.mod'
        replacements = []
        if not only and descriptor.is_file():
            try:
                replacements = fields(parse(descriptor.read_text('utf-8-sig')), 'replace_path')
            except (ValueError, UnicodeError) as exc:
                report['diagnostics'].append({'file': str(descriptor), 'error': str(exc)})
        masks.append([str(v).replace('\\', '/').strip('/').lower() for v in replacements if isinstance(v, str)])
        dirs = [root] if only else [root / p for p in ('gfx', 'interface', 'common/units', 'localisation')]
        for directory in dirs:
            if not directory.is_dir():
                continue
            for path in sorted(directory.rglob('*')):
                if not path.is_file() or not path.resolve().is_relative_to(root):
                    continue
                rel = ('gfx/' if only else '') + path.relative_to(root).as_posix()
                files[rel.lower()] = (rank, path, rel)
    # Higher-layer replace_path hides lower-layer files, as does an identical path.
    active = [record for key, record in files.items()
              if not any(key == mask or key.startswith(mask + '/')
                         for layer in masks[record[0] + 1:] for mask in layer)]
    file_index = {rel.lower(): (rank, path) for rank, path, rel in active}
    for rank, path, rel in sorted(active, key=lambda item: (item[0], item[2])):
        if path.suffix.lower() == '.yml' and rel.lower().startswith('localisation/'):
            try:
                language = None
                for line, text in enumerate(path.read_text('utf-8-sig').splitlines(), 1):
                    header = re.match(r'\s*(l_\w+):\s*$', text)
                    if header:
                        language = header.group(1)
                    entry = re.match(r'\s*([^\s:#]+):\s*\d*\s*"((?:\\.|[^"\\])*)"', text)
                    if entry:
                        report['localisation'].append({'key': entry.group(1), 'text': entry.group(2),
                            'language': language, 'file': str(path), 'line': line})
            except UnicodeError as exc:
                report['diagnostics'].append({'file': str(path), 'error': str(exc)})
            continue
        if path.suffix.lower() not in ('.txt', '.asset', '.gfx'):
            continue
        try:
            text = path.read_text('utf-8-sig')
            nodes = parse(text)
        except (ValueError, UnicodeError, RecursionError) as exc:
            report['diagnostics'].append({'file': str(path), 'error': str(exc)})
            continue
        def register(kind, name, node):
            record = {'kind': kind, 'name': name, 'file': str(path), 'relative_path': rel,
                      'line': node['line'], 'code': node['code'], 'fields': node['value'],
                      'layer': rank}
            index.setdefault((kind, name), []).append(record)
            report['definitions'].append(record)
            if kind == 'entity' and rank == len(roots) - 1:
                primary_entities.add(name)
        for node in walk(nodes):
            kind = (node['key'] or '').lower()
            if kind in ('entity', 'pdxmesh', 'animation', 'spritetype') and isinstance(node['value'], list):
                name = scalar(node['value'], 'name')
                if name:
                    register(kind, name, node)
        if rel.lower().startswith('common/units/'):
            kind = 'equipment' if '/equipment/' in rel.lower() else 'unit'
            for wrapper in nodes:
                if wrapper['key'] not in ('equipments', 'sub_units') or not isinstance(wrapper['value'], list):
                    continue
                for node in wrapper['value']:
                    if node['key'] and isinstance(node['value'], list):
                        register(kind, node['key'], node)
        if 'graphic_db/' in rel.lower():
            for country in nodes:
                if not isinstance(country['value'], list):
                    continue
                for equipment in country['value']:
                    if not isinstance(equipment['value'], list):
                        continue
                    for pool in fields(equipment['value'], 'pool'):
                        if not isinstance(pool, list):
                            continue
                        def names(key):
                            return [n['value'] for group in fields(pool, key) if isinstance(group, list)
                                    for n in group if isinstance(n['value'], str)]
                        report['pools'].append({'country': country['key'], 'equipment': equipment['key'],
                            'models': names('models'), 'icons': names('icons'), 'weight': scalar(pool, 'weight'),
                            'file': str(path), 'line': equipment['line'], 'layer': rank})

    for name in sorted(primary_entities | {name for p in report['pools']
                       if p['layer'] == len(roots) - 1 for name in p['models']}):
        candidate = {'entity': name, 'pools': [p for p in report['pools'] if name in p['models']],
                     'declarations': [], 'files': [], 'unresolved': [], 'conflicts': [],
                     'related_files': [], 'modes': []}
        seen, visiting, physical = set(), set(), set()

        def file_ref(raw, decl):
            normalized = raw.replace('\\', '/')
            relative = Path(decl['relative_path']).parent.as_posix() + '/' + normalized
            keys = [normalized, relative] if normalized.lower().startswith(('gfx/', 'interface/')) else [relative, normalized]
            for key in keys:
                if '..' in key.split('/') or ':' in key:
                    continue
                hit = file_index.get(key.lower())
                if hit:
                    physical.add(str(hit[1]))
                    if hit[1].suffix.lower() == '.mesh':
                        # Explicit declarations may omit embedded mesh materials.
                        candidate['unresolved'].append({'kind': 'embedded_mesh_materials', 'name': raw,
                            'reason': '网格内嵌材质未解码，邻近贴图仅供确认'})
                        candidate['related_files'].extend(str(p) for p in sorted(hit[1].parent.iterdir())
                            if p.suffix.lower() in ('.dds', '.tga') and p.is_file())
                    return
            candidate['unresolved'].append({'kind': 'file', 'name': raw, 'from': decl['file']})

        def visit(kind, symbol):
            key = (kind, symbol)
            if key in visiting:
                candidate['unresolved'].append({'kind': 'cycle', 'name': symbol})
                return
            if key in seen:
                return
            seen.add(key)
            records = index.get(key, [])
            if not records:
                candidate['unresolved'].append({'kind': kind, 'name': symbol})
                return
            if len(records) > 1:
                candidate['conflicts'].append({'kind': kind, 'name': symbol,
                    'sources': [{'file': r['file'], 'line': r['line']} for r in records]})
            visiting.add(key)
            for decl in records:
                candidate['declarations'].append({'kind': kind, 'name': symbol,
                    'file': decl['file'], 'line': decl['line'], 'code': decl['code']})
                for node in walk(decl['fields']):
                    field, val = (node['key'] or '').lower(), node['value']
                    if isinstance(val, str):
                        if field in ('clone', 'pdxmesh', 'archetype', 'parent'):
                            target = {'clone': kind, 'pdxmesh': 'pdxmesh', 'archetype': 'equipment', 'parent': 'equipment'}[field]
                            if field not in ('parent', 'archetype') or kind == 'equipment':
                                visit(target, val)
                        if field in ('file', 'texturefile', 'diffuse', 'normal', 'specular', 'texture_diffuse', 'texture_normal', 'texture_specular'):
                            file_ref(val, decl)
                        if field in ('particle', 'soundeffect', 'light'):
                            candidate['unresolved'].append({'kind': field, 'name': val, 'reason': '外部效果依赖，当前仅记录'})
                    elif field == 'animation' and kind == 'pdxmesh':
                        target = scalar(val, 'type')
                        if target:
                            visit('animation', target)
                    elif field == 'attach':
                        candidate['modes'].append('attachment')
                        for attach in val:
                            if attach['key'] != 'name' and isinstance(attach['value'], str):
                                visit('entity', attach['value'])
                if kind == 'entity':
                    candidate['modes'].append('clone' if scalar(decl['fields'], 'clone') else 'mesh_entity')
                if kind == 'pdxmesh' and fields(decl['fields'], 'animation'):
                    candidate['modes'].append('animated')
                if fields(decl['fields'], 'meshsettings'):
                    candidate['modes'].append('material_settings')
            visiting.remove(key)

        visit('entity', name)
        for pool in candidate['pools']:
            visit('equipment', pool['equipment'])
            # Icon pools and model pools may be separate siblings.
            for sibling in report['pools']:
                if (sibling['country'], sibling['equipment']) == (pool['country'], pool['equipment']):
                    for icon in sibling['icons']:
                        visit('spritetype', icon)
        equipment_keys = {symbol for kind, symbol in seen if kind == 'equipment'}
        candidate['unit_bindings'] = []
        for (kind, unit), definitions in index.items():
            if kind != 'unit':
                continue
            for decl in definitions:
                need_keys = {n['key'] for needs in fields(decl['fields'], 'need')
                             if isinstance(needs, list) for n in needs}
                sprite = scalar(decl['fields'], 'sprite')
                if equipment_keys & need_keys or (sprite and name == sprite + '_entity'):
                    candidate['unit_bindings'].append({'unit': unit, 'sprite': sprite,
                        'equipment': sorted(equipment_keys & need_keys), 'file': decl['file'],
                        'line': decl['line'], 'code': decl['code']})
        candidate['localisation'] = [r for r in report['localisation']
                                     if r['key'] in equipment_keys | {name}]
        candidate['files'] = sorted(physical)
        candidate['related_files'] = sorted(set(candidate['related_files']))
        candidate['modes'] = sorted(set(candidate['modes']))
        candidate['status'] = 'needs_review' if candidate['unresolved'] or candidate['conflicts'] or report['diagnostics'] else 'references_resolved'
        report['candidates'].append(candidate)
    report['summary'] = {'candidates': len(report['candidates']), 'pools': len(report['pools']),
                         'definitions': len(report['definitions']), 'parse_errors': len(report['diagnostics'])}
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='只读识别 Mod 或 gfx 目录，输出可追溯 JSON')
    parser.add_argument('source')
    parser.add_argument('--dependency', action='append', default=[])
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    Path(args.output).write_text(json.dumps(scan_source(args.source, args.dependency), ensure_ascii=False, indent=2), 'utf-8')
