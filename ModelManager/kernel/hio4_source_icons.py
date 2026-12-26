"""Resolve equipment-designer icon evidence without guessing from filenames."""
import hashlib
from pathlib import Path, PurePosixPath
import re

from hio4_source_scan import scalar


def designer_icon_name(prefix, icon):
    return f"GFX_{prefix}_{icon['icon_uid'].replace('-', '')}"


def resolve_designer_icon(graph, token):
    if re.fullmatch(r'GFX_[A-Za-z0-9_]+', token):
        definition = graph.definition('spritetype', token)
        nodes = definition['node']['value']
        frames = scalar(nodes, 'noOfFrames')
        if frames not in (None, '1'):
            raise ValueError('多帧图标需人工确认')
        token = scalar(nodes, 'texturefile')
        if not token:
            raise ValueError('图标声明缺少 texturefile')
        context = definition['relative']
    else:
        context = None
    info = graph.file(token, context)
    relative = PurePosixPath(info['relative'])
    if relative.suffix.lower() != '.dds' or not relative.parts or relative.parts[0].lower() != 'gfx':
        raise ValueError('装备设计器图标需要 gfx 下的 DDS 文件')
    return info


def generic_game_icon(graph, info):
    """Check the effective DDS owner, not the sprite declaration or layer number."""
    if info['layer'] not in graph.game_layers:
        return False
    stem = PurePosixPath(info['relative']).stem.casefold()
    return bool(re.search(r'(?:^|[_.-])generic(?:[_.-]|$)', stem))


def model_icon_candidate(found, *, unscoped=False):
    """Unscoped equipment/tech defaults in the game layer are shared artwork."""
    return bool(found and not found.get('generic_game_icon')
                and not (unscoped and found.get('game_asset')))


def select_designer_icon(graph, memberships, route, origin, template=None):
    from hio4_source_build import route_for_equipment
    discovered = {key.lower(): route for key in (template or {}).get('equipment_types', [])}
    def matches(key):
        if not key:return False
        if key.lower() in discovered:return True
        if template and template.get('archetype')==re.sub(r'_\d+$','',key):return True
        return route_for_equipment(key, discovered)==route
    evidence = [e for e in memberships if e.get('icon') and matches(e.get('equipment'))
                and e.get('country') in (origin, 'default', None)]
    # Explicit variant pairing takes precedence, then a country-specific pool.
    def priority(item):
        return item.get('kind') in ('create_equipment_variant.model', 'set_equipment_variant.model'), item.get('country') == origin

    if not evidence:
        return None
    strongest = max(map(priority, evidence))
    files = {}
    for row in evidence:
        if priority(row) != strongest:
            continue
        try:
            resolved = resolve_designer_icon(graph, row['icon'])
        except (OSError, ValueError):
            return None
        if not generic_game_icon(graph, resolved):
            files.setdefault(resolved['path'], (resolved, row))
    if len(files) != 1:
        return None
    return next(iter(files.values()))


class DesignerIconRegistrar:
    def __init__(self, state, new_uid):
        self.state = state
        self.new_uid = new_uid
        self.sources = {Path(s['root_path']).resolve(): s['source_uid'] for s in state['sources'] if s.get('root_path')}
        self.resources = {(r['source_uid'], r['relative_path']): r for r in state['resources']}

    def bind(self, model, family, game_tag, archetype, selected):
        if selected is None:
            return False
        info, evidence = selected
        path = Path(info['path'])
        relative = PurePosixPath(info['relative'])
        root = path.parents[len(relative.parts) - 1].resolve()
        if not path.resolve().is_relative_to(root):
            return False
        try:
            data = path.read_bytes()
        except OSError:
            return False
        if not data.startswith(b'DDS '):
            return False
        digest = hashlib.sha256(data).hexdigest()
        source_uid = self.sources.get(root)
        if source_uid is None:
            source_uid = self.new_uid()
            self.sources[root] = source_uid
            self.state['sources'].append(dict(source_uid=source_uid, root_path=str(root), name=root.name,
                                              kind='source_designer_icon'))
        key = (source_uid, relative.as_posix())
        resource = self.resources.get(key)
        if resource is None:
            resource = dict(resource_uid=self.new_uid(), source_uid=source_uid, relative_path=key[1],
                            sha256=digest, size=len(data), original_path=str(path), file_type='texture', usage='icon')
            self.resources[key] = resource
            self.state['resources'].append(resource)
        elif resource.get('sha256') != digest:
            return False
        resource_uid = resource['resource_uid']
        self.state['icons'].append(dict(
            icon_uid=self.new_uid(), source_uid=source_uid, resource_uid=resource_uid, relative_path=key[1],
            model_uid=model['model_uid'], family_uid=family['family_uid'], game_tag=game_tag, archetype=archetype,
            enabled=True, auto_binding=True, add_to_pool=True, default_for_chassis=False,
            origin=dict(file=evidence['file'], line=evidence['line'], icon=evidence['icon'])
        ))
        return True


def auto_icon_targets(selected):
    from collections import defaultdict
    from hio4_source_build import binding_spec, model_bindings
    targets = defaultdict(set)
    for model, _, deployment in selected:
        for binding in model_bindings(model):
            archetype = binding_spec(binding)[0]
            targets[(model['model_uid'], archetype)].add(deployment['game_tag'])
    return targets


def sync_auto_icon_families(state):
    models = {model['model_uid']: model for model in state['models'] if not model.get('deleted')}
    icons = []
    for icon in state['icons']:
        if icon.get('auto_binding'):
            model = models.get(icon['model_uid'])
            if not model:
                continue
            icon['family_uid'] = model['family_uid']
        icons.append(icon)
    state['icons'] = icons
