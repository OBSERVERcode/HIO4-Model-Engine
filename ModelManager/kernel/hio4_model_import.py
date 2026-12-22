"""Compile model registrations against the effective game and gameplay host."""
from collections import defaultdict
from pathlib import Path
import re

from hio4_named_routes import KEY, blocks
from hio4_source_cutoff import span_edit
from hio4_source_scan import fields, parse, scalar, walk
from hio4_symbols import localized_name



UTT_WORKSHOP_ID = '3413890094'
LANGUAGES = ('english', 'simp_chinese')
DEFAULTS = dict(package_mode='patch', shield_game_models=False, shield_game_icons=False,
                designer_scope='selected', blank_designer=False, joint_medium_mask=False, joint_medium_tag='USA', shield_shared=True, add_icons=True, method='auxiliary', trigger='technology', event_timing='startup',
                add_models=True, shield_host=False, shield_icons=False, name_language='auto', name_format='[{year}] {name}',
                debug_names=False, host_kind='vanilla', host_path='')


def import_settings(record):
    options = {**DEFAULTS, **(record or {})}
    from hio4_symbols import check_name_format
    check_name_format(options['name_format'])
    for field, values in {
        'name_language': ('en','zh','auto'),
        'designer_scope': ('selected','modern','all'),
        'package_mode': ('patch','standalone'), 'method': ('auxiliary', 'hybrid', 'chassis_pool'), 'trigger': ('technology', 'event'),
        'event_timing': ('startup', 'research'), 'host_kind': ('vanilla', 'utt', 'kr', 'rt56', 'tech60', 'custom'),
    }.items():
        if options[field] not in values:
            raise ValueError('未知模型导入设置：' + field)
    for field, default in DEFAULTS.items():
        if isinstance(default, bool) and type(options[field]) is not bool:
            raise ValueError('模型导入设置必须是开关：' + field)
    if options['host_kind'] == 'vanilla' and 'shield_game_models' not in (record or {}):
        options['shield_game_models'] |= options['shield_host']
        options['shield_game_icons'] |= options['shield_icons']
    if options['method'] != 'auxiliary':
        options['trigger'] = 'technology'
    options['joint_medium_mask'] &= options['host_kind'] == 'vanilla' and options['shield_game_models']
    if options['joint_medium_mask']:
        tag = str(options['joint_medium_tag']).strip().upper()
        if not re.fullmatch('[A-Z0-9]{3}', tag) or tag == 'GEN':
            raise ValueError('联合屏蔽需要三个字符的国家代码，例如 USA')
        options['joint_medium_tag'] = tag
    return options


def _entries(nodes, wrapper):
    return (node for group in blocks(nodes, wrapper) for node in group
            if node['key'] and isinstance(node['value'], list))


def _number(body, key, default=0):
    value = scalar(body, key)
    return int(value) if value and value.isdecimal() else default


def _registered_host(game, settings):
    if settings['host_kind'] == 'vanilla':
        return game
    kind=settings['host_kind']
    if kind in ('kr','rt56','tech60'):
        from hio4_portable import workshop_root,valid_workshop,workshop_host
        path=settings['host_path'] or workshop_root(kind,game)
        if not valid_workshop(kind,path):raise ValueError('请选择正确的宿主目录 '+' '.join(workshop_host(kind)))
        return Path(path).resolve()
    provided = settings['host_path']
    if provided and provided!='@utt':
        return Path(provided).expanduser().resolve()
    if settings['host_kind'] == 'utt':
        return game.parents[1] / 'workshop' / 'content' / '394360' / UTT_WORKSHOP_ID
    raise ValueError('请在模型导入设置中选择宿主 Mod 根目录')


class PositionConflict(ValueError):
    def __init__(self, message, kind, candidates):
        super().__init__(message)
        self.kind = kind
        self.candidates = candidates


class EquipmentHost:
    def __init__(self, game_root, options):
        if not game_root or not (Path(game_root) / 'common/units').is_dir():
            raise ValueError('模型导入需要已安装的游戏根目录')
        self.options = options
        self.game = Path(game_root).resolve()
        self.root = _registered_host(self.game, options)
        self.profile_key = self.root.as_posix().casefold() if options['host_kind'] == 'custom' else options['host_kind']
        self.mappings = options.get('host_mappings', {}).get(self.profile_key, {})
        from hio4_asset_resources import local_workshop_dependencies

        declared, self.dependency_issues = local_workshop_dependencies(self.root, str(self.game), []) if self.root != self.game else ([], [])
        self.roots = list(dict.fromkeys((self.game, *declared, self.root)))
        self.files, self.parsed = {}, {}
        self.types, self.technologies, self.sprites = {}, {}, defaultdict(set)
        self.sprite_sources = defaultdict(lambda: defaultdict(list))
        self.texts = {}
        self.generated = set()
        self.name = ''
        for root in self.roots:
            descriptor = root / 'descriptor.mod'
            if root != self.game:
                if not descriptor.is_file() or not (root / 'common').is_dir():
                    raise ValueError(f'宿主 Mod 缺少 descriptor.mod 或 common：{root}')
                metadata = parse(descriptor.read_text('utf-8-sig'))
                name = scalar(metadata, 'name')
                if not name:
                    raise ValueError(f'宿主 Mod 缺少启动器名称：{descriptor}')
                if root == self.root:
                    self.name = name
                for mask in fields(metadata, 'replace_path'):
                    path = mask.replace('\\', '/').strip('/').lower()
                    self.files = {key: value for key, value in self.files.items()
                                  if key != path and not key.startswith(path + '/')}
            for folder in ('common/units', 'common/technologies', 'common/scripted_effects',
                           'common/on_actions', 'common/special_projects', 'events'):
                for file in sorted((root / folder).rglob('*.txt')):
                    rel = file.relative_to(root).as_posix()
                    if '/equipment/modules/' not in rel:
                        self.files[rel.lower()] = (root, file)

    def source(self, record, field, symbol):
        root, path, node = record[:3]
        return dict(field=field, symbol=symbol, relative=path.relative_to(root).as_posix(), line=node['line'],
                    layer='game' if root == self.game else 'host' if root == self.root else 'dependency')

    def effective_graphics(self, folder, extension, *, models=False):
        from hio4_source_graph import iter_source_files
        active = {}
        layers = list(self.roots)
        if (models and self.options['shield_game_models']) or (
                not models and self.options['shield_game_icons'] and folder.endswith('graphic_db')):
            from hio4_game_library import packages
            layers[1:1] = list(packages(self.game))
        for root in layers:
            descriptor = root / 'descriptor.mod'
            if descriptor.is_file():
                for mask in fields(parse(descriptor.read_text('utf-8-sig')), 'replace_path'):
                    mask = mask.replace(chr(92), '/').strip('/').lower()
                    active = {k:v for k,v in active.items() if k != mask and not k.startswith(mask+'/')}
            for path in iter_source_files(root / folder, root):
                if path.suffix.lower() == extension:
                    relative = path.relative_to(root).as_posix()
                    active[relative.lower()] = relative, path
        return active

    def shield_source(self, path, kind):
        if self.origin(path).is_relative_to(self.game):
            return self.options['shield_game_' + kind]
        return self.options['shield_host' if kind == 'models' else 'shield_icons']

    def origin(self, path):
        for base in (self.game/'dlc', self.game/'integrated_dlc'):
            if path.is_relative_to(base):
                return base/path.relative_to(base).parts[0]
        return next(root for root in reversed(self.roots) if path.is_relative_to(root))

    def read(self, path):
        if path not in self.parsed:
            raw = path.read_bytes()
            encoding = 'utf-8-sig' if raw.startswith(b'\xef\xbb\xbf') else 'utf-8'
            text = raw.decode(encoding)
            self.parsed[path] = text, encoding, parse(text, spans=True)
        return self.parsed[path]

    def text(self, path):
        if path not in self.texts:
            self.texts[path] = path.read_bytes().decode('utf-8-sig', errors='replace')
        return self.texts[path]

    def load(self, archetype):
        if archetype in self.types:
            return
        types, technologies = {}, {}
        duplicate = None
        pattern = re.compile(r'\b' + re.escape(archetype) + r'\b', re.I)
        for rel, (root, path) in self.files.items():
            if not rel.startswith('common/units/equipment/') or not pattern.search(self.text(path)):
                continue
            nodes = self.read(path)[2]
            for node in _entries(nodes, 'equipments'):
                if node['key'] == archetype or scalar(node['value'], 'archetype') == archetype:
                    if node['key'] in types:
                        raise ValueError(f'宿主装备定义重复：{node["key"]}')
                    types[node['key']] = (root, path, node)
            for node in _entries(nodes, 'duplicate_archetypes'):
                if node['key'] == archetype:
                    duplicate = (root, path, node)
        self.types[archetype] = types
        self.technologies[archetype] = technologies
        if duplicate:
            self._expand_duplicate(archetype, duplicate, types)
        if not types:
            return
        references = re.compile(r'\b(?:' + '|'.join(map(re.escape, sorted(types))) + r')\b')
        for rel, (root, path) in self.files.items():
            technology_file = rel.startswith('common/technologies/')
            unit_file = rel.startswith('common/units/') and not rel.startswith('common/units/equipment/')
            if not (technology_file or unit_file) or not references.search(self.text(path)):
                continue
            nodes = self.read(path)[2]
            if technology_file:
                for node in _entries(nodes, 'technologies'):
                    enabled = {item['value'] for group in blocks(node['value'], 'enable_equipments')
                               for item in group if isinstance(item['value'], str)}
                    if enabled & types.keys():
                        technologies[node['key']] = (root, path, node, enabled)
            else:
                for node in _entries(nodes, 'sub_units'):
                    sprite = scalar(node['value'], 'sprite')
                    for need in blocks(node['value'], 'need'):
                        if sprite and any(item['key'] in types and item['value'] not in ('0', '0.0') for item in need):
                            self.sprites[archetype].add(sprite)
                            self.sprite_sources[archetype][sprite].append(
                                self.source((root, path, node), 'need → sprite', sprite))

    def _expand_duplicate(self, archetype, duplicate, types):
        root, path, definition = duplicate
        base = scalar(definition['value'], 'archetype')
        if not base or base == archetype:
            return
        self.load(base)
        original = self.types[base]
        if base not in original:
            return
        types[archetype] = (root, path, {**parse(f'{archetype} = {{ is_archetype = yes }}')[0], 'line': definition['line']})
        for key, (_, _, node) in original.items():
            suffix = key.removeprefix(base)
            if not re.fullmatch(r'_\d+', suffix):
                continue
            copied = []
            for field in node['value']:
                if field['key'] == 'parent' and isinstance(field['value'], str):
                    parent = field['value']
                    copied.append('parent = ' + (archetype + parent[len(base):] if parent.startswith(base) else parent))
                elif field['key'] in ('year', 'visual_level', 'priority', 'module_slots', 'is_buildable'):
                    copied.append(field['code'])
            concrete = archetype + suffix
            raw = f'{concrete} = {{ archetype = {archetype} ' + ' '.join(copied) + ' }'
            types.setdefault(concrete, (root, path, {**parse(raw)[0], 'line': definition['line']}))
            self.generated.add(concrete)

    def family_for(self, key):
        if not KEY.fullmatch(key):
            return None
        family = re.sub(r'_\d+$', '', key)
        self.load(family)
        record = self.types[family].get(family)
        if record and scalar(record[2]['value'], 'is_archetype') == 'yes' and key in self.types[family]:
            return family
        explicit = set()
        for relative, (_, path) in self.files.items():
            if not relative.startswith('common/units/equipment/'):
                continue
            if key not in self.text(path):
                continue
            for node in _entries(self.read(path)[2], 'equipments'):
                if node['key'] == key and (target := scalar(node['value'], 'archetype')):
                    explicit.add(target)
        return next(iter(explicit)) if len(explicit) == 1 else None

    def tiers(self, archetype, parent=None):
        self.load(archetype)
        types = self.types[archetype]
        prefix = re.sub(r'_\d+$', '', parent) if parent in types else archetype
        numbered = {key for key in types if re.fullmatch(re.escape(prefix) + r'_\d+', key)}
        eligible = numbered or (types.keys() - {archetype})
        options = []
        for tech, (_, _, node, enabled) in self.technologies[archetype].items():
            year = _number(node['value'], 'start_year')
            for equipment in enabled & eligible:
                record = types[equipment][2]['value']
                if scalar(record, 'is_buildable') == 'no':
                    continue
                if year:
                    options.append((year, tech, equipment))
        return sorted(set(options))

    def numbered_tiers(self, archetype, parent=None):
        tiers = self.tiers(archetype, parent)
        if self.root != self.game and archetype == 'modern_tank_chassis':
            standard = {f'modern_tank_chassis_{index}': index for index in range(10)}
            if all(row[2] in standard for row in tiers):
                return [(standard[row[2]], row) for row in tiers]
        return list(enumerate(tiers, 1))

    def resolve(self, spec, service_year, requires_tech, tier_override=None):
        archetype, parent, fallback_sprite, role = spec
        tiers = self.tiers(archetype, parent)
        types = self.types[archetype]
        if parent not in types and not tiers:
            raise ValueError(f'宿主无具体装备定义：{archetype} / {parent}')
        from hio4_years import tier_floor
        year_to_use = tier_floor(service_year,(row[0] for row in tiers))
        if tiers and year_to_use is None:
            raise ValueError(f'{archetype} · {service_year} 早于首个科技档位，请核对服役起始年份')
        candidates = [row for row in tiers if row[0] == year_to_use]
        if len(candidates) > 1:
            key = str(year_to_use)
            preferred = (tier_override or {}).get(key)
            picked = [row for row in candidates if preferred == f'{row[1]}/{row[2]}']
            if not picked:
                raise PositionConflict(f'{archetype} 在 {key} 年有多个档位',
                    'host_tier_conflict', [
                        dict(id=f'{tech}/{equipment}', year=year, tech=tech, equipment=equipment,
                             evidence=self.source(self.technologies[archetype][tech], 'enable_equipments', equipment))
                        for year, tech, equipment in candidates])
            candidates = picked
        chosen = candidates[0] if candidates else None
        if requires_tech and not chosen:
            raise ValueError(f'宿主没有从科技启用 {archetype} 的可用档位')
        if chosen:
            year, tech, equipment = chosen
            parent = scalar(types[equipment][2]['value'], 'parent') or (parent if parent in types else equipment)
        else:
            year, tech, equipment = service_year, None, parent
        options = self.sprites[archetype]
        sprite = (fallback_sprite if fallback_sprite in options or len(options) != 1 else next(iter(options)))
        modern_sprites = {
            'modern_tank_chassis': 'modern_armor',
            'modern_tank_artillery_chassis': 'modern_sp_artillery_brigade',
            'modern_tank_aa_chassis': 'modern_sp_anti_air_brigade',
            'modern_tank_destroyer_chassis': 'medium_armor',
        }
        if archetype in modern_sprites:
            preferred = modern_sprites[archetype] if self.root != self.game else 'medium_armor'
            if preferred in options:
                sprite = preferred
        return dict(archetype=archetype, parent=parent, sprite=sprite, role=role,
                    year=year, tech=tech, equipment=equipment)

    def resolve_position(self, spec, service_year, requires_tech, selected=None):
        canonical, parent, sprite, role = spec
        override = self.mappings.get(canonical, {})
        target = override.get('archetype') or canonical
        explicit_sprite = override.get('sprite') or ''
        if not KEY.fullmatch(target) or (explicit_sprite and not KEY.fullmatch(explicit_sprite)):
            raise ValueError('宿主装备族或精灵标识符无效')
        self.load(target)
        types = self.types[target]
        family = types.get(target)
        if not family or scalar(family[2]['value'], 'is_archetype') != 'yes':
            raise ValueError(f'宿主未定义装备族 {target}，请检查装备定位映射')
        if parent not in types:
            roots = [key for key, (_, _, node) in types.items() if key != target and not scalar(node['value'], 'parent')]
            if len(roots) == 1:
                parent = roots[0]
        evidence = self.sprites[target] | {
            value for _, _, node in types.values() if (value := scalar(node['value'], 'sprite'))}
        if not sprite and len(evidence) == 1:
            sprite = next(iter(evidence))
        tiers=dict(override.get('tiers') or {})
        if selected and selected.get('equipment'):
            service_year=selected['year']
            tiers[str(service_year)]=selected['technology']+'/'+selected['equipment']
        result = self.resolve((target, parent, sprite, role), service_year, requires_tech, tiers)
        if selected and selected.get('equipment') and result['equipment']!=selected['equipment']:
            raise ValueError(f"{target} 指定的装备档位已失效，请重新选择")
        if explicit_sprite:
            if explicit_sprite not in evidence:
                raise ValueError(f'宿主未为 {target} 定义精灵 {explicit_sprite}')
            result['sprite'] = explicit_sprite
        elif evidence and result['sprite'] not in evidence:
            if len(evidence) == 1:
                result['sprite'] = next(iter(evidence))
            else:
                raise PositionConflict(f'宿主精灵有多个候选：{target}', 'host_sprite_conflict', [
                    dict(id=value, sprite=value, evidence=next(iter(self.sprite_sources[target][value]),
                         self.source(family, 'archetype', target))) for value in sorted(evidence)])
        if not result['sprite']:
            raise ValueError(f'无法识别 {target} 的宿主精灵')
        return {**result, 'canonical_archetype': canonical}

    def trace(self, position):
        archetype = position['archetype']
        records = self.types[archetype]
        equipment = position['equipment']
        chain = [self.source(records[archetype], 'archetype', archetype)]
        seen = {archetype}
        while equipment and equipment not in seen and equipment in records:
            seen.add(equipment)
            record = records[equipment]
            chain.append(self.source(record, 'equipment' if len(chain) == 1 else 'parent', equipment))
            equipment = scalar(record[2]['value'], 'parent')
        chain.extend(self.sprite_sources[archetype][position['sprite']][:4])
        tech = position['tech']
        if tech:
            record = self.technologies[archetype][tech]
            chain.append(self.source(record, 'enable_equipments', tech))
            if not fields(record[2]['value'], 'folder'):
                chain.extend(self.tech_grants(tech))
        return chain

    def tech_grants(self, tech):
        results = []
        for rel, (root, path) in self.files.items():
            if not rel.startswith(('events/', 'common/scripted_effects/', 'common/on_actions/', 'common/special_projects/')):
                continue
            text = path.read_text('utf-8-sig', errors='replace')
            if tech not in text or 'set_technology' not in text:
                continue
            try:
                nodes = self.read(path)[2]
            except (ValueError, UnicodeError):
                continue
            for node in walk(nodes):
                if node['key'] == 'set_technology' and isinstance(node['value'], list) and fields(node['value'], tech):
                    results.append(self.source((root, path, node), 'set_technology', tech))
                    if len(results) == 8:
                        return results
        return results

    def model_binding(self, archetype, parent=None, sprite=None):
        self.load(archetype)
        candidates = self.types[archetype]
        if archetype not in candidates or scalar(candidates[archetype][2]['value'], 'is_archetype') != 'yes':
            return None
        concrete = {key: row for key, row in candidates.items() if key != archetype}
        parents = [key for key, row in concrete.items() if not scalar(row[2]['value'], 'parent')]
        sprite_names = sorted(self.sprites[archetype] | {
            value for _, _, node in candidates.values() if (value := scalar(node['value'], 'sprite'))})
        numbered_roots = [key for key in parents if re.fullmatch(re.escape(archetype) + r'_\d+', key)]
        choices = numbered_roots or parents
        parent = parent or (choices[0] if len(choices) == 1 else None)
        sprite = sprite or (sprite_names[0] if len(sprite_names) == 1 else None)
        report = dict(archetype=archetype, equipment_types=sorted(candidates), parent_candidates=sorted(concrete),
                      sprite_candidates=sprite_names, dependencies=[self.name] if self.name else [],
                      definition_source=str(candidates[archetype][1]))
        if parent not in concrete or sprite not in sprite_names:
            return dict(report, issue='请选择宿主中已定义的具体父型号和精灵')
        return dict(report, parent=parent, sprite=sprite, modules={}, module_slots=True)


def host_preview(project, options, route, service_year, *, review=False):
    from hio4_source_build import binding_spec, project_binding

    canonical = route.get('archetype') or 'modern_tank_chassis'
    kind=(options or {}).get('host_kind','vanilla')
    manual=((options or {}).get('host_mappings') or {}).get(kind,{}).get(canonical)
    if kind in ('utt','kr','vanilla','rt56','tech60') and not review and not manual:
        from hio4_tier_plan import catalog
        row=catalog(kind).get(canonical)
        label={'utt':'UTT 3.0','kr':'Kaiserreich (KR)','vanilla':'原版','rt56':'RT56','tech60':'Tech60'}[kind]
        if row:
            if type(service_year) is not int or not 1800<=service_year<=2200:raise ValueError('请输入 1800–2200 的服役年份')
            tiers=[dict(year=t['year'],tech=t['technology'],equipment=t['equipment']) for t in row['tiers']]
            from hio4_years import tier_floor
            floor=tier_floor(service_year,(x['year'] for x in tiers)) if tiers else None
            candidates=[x for x in tiers if x['year']==floor]
            best=candidates[0] if len(candidates)==1 else None
            result=dict(profile_key=kind,name=label,root=(project.get('game_root') if kind=='vanilla' else options.get('host_path')) or ('@utt' if kind=='utt' else ''),
                        canonical=canonical,tiers=tiers,dependency_issues=[],evidence=[],builtin=True)
            if best:result['position']=dict(**best,archetype=row['family'],parent=next(t['base'] for t in row['tiers'] if t['equipment']==best['equipment']),sprite=row['sprite'])
            elif candidates:result['issue']='同年多个科技候选，请核对宿主条件'
            elif row.get('special') and not tiers:result['issue']='特殊项目解锁，见游戏定位链路'
            else:result['issue']='无对应的 '+label+' 科技 '+canonical
            return result
    host = EquipmentHost(project.get('game_root'), import_settings(options))
    try:
        spec = binding_spec(project_binding({**route, 'archetype': canonical,
                                             'route_uid': route.get('route_uid', '')}))
    except ValueError:
        spec = (canonical, route.get('parent') or '', route.get('sprite') or '', route.get('code') or '')
    if type(service_year) is not int or not 1800 <= service_year <= 2200:
        raise ValueError('请输入 1800–2200 的服役年份')
    result = dict(profile_key=host.profile_key, name=host.name, root=str(host.root), canonical=canonical,
                  dependency_issues=host.dependency_issues)
    try:
        resolved = host.resolve_position(spec, service_year, requires_tech=False)
    except PositionConflict as error:
        result.update(issue=str(error), tiers=[], conflict=dict(kind=error.kind, candidates=error.candidates,
                                                               service_year=service_year, archetype=canonical))
    except ValueError as error:
        result.update(issue=str(error), tiers=[])
    else:
        result.update(position=resolved, evidence=host.trace(resolved),
                      tiers=[dict(year=y, tech=t, equipment=e)
                             for y, t, e in host.tiers(resolved['archetype'], resolved['equipment'])])
    if review:
        from hio4_skill_review import review_host
        result['skill'] = review_host(host, result.get('position', {}).get('archetype') or canonical)
    return result


