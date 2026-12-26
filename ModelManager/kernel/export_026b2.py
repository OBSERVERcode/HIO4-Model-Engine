"""Isolated B-2 test export. Optional and shared textures require the model-first B-2 DLL."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import csv
import re
import shutil

from hio4_core import load, validate
from hio4_source_graph import read_declarations
from independent_assets import retained
from mod_export import delivery, export_mod
from plugin_export import appearance, finish_export, quoted
from project_library import read_only
import cross_language
from model_first_026b2 import model_first, compile_profiles
from air_pools_026b2 import aircraft_pools, separate_textures
import production_icons_026b2

VERSION = '0.9.26-B-2'
FOLDER = 'H4_Cross_026_B2'
ASSET = 'gfx/entities/zzzz_h4_cross.asset'
GUI = 'interface/equipmentupgradedesignerwindow.gui'
CLONE = re.compile(r'entity = \{ clone = "([^"]+)" name = "([^"]+)" \}')


def split_assets(files, roots):
    """Use the effective parent declaration's directory, keeping the original aliases."""
    clones = []
    for line in files[ASSET].splitlines():
        match = CLONE.fullmatch(line)
        if not match:
            raise ValueError('无法识别 026 克隆声明 ' + line)
        clones.append((match[1], line))
    parents = {name: set() for name, _ in clones}
    sources = {}
    for root in roots:
        for path in (root / 'gfx/entities').rglob('*.asset'):
            sources[path.relative_to(root).as_posix().casefold()] = (root, path)
    for root, path in sources.values():
        # Skip unrelated files before invoking the full declaration parser.
        if not parents.keys() & set(re.findall(r'[\w.-]+', path.read_text('utf-8-sig', errors='replace'))):
            continue
        records, error = read_declarations(path)
        if error and not records:
            raise ValueError('实体文件无法解析 ' + str(path))
        for kind, name, _ in records:
            if kind == 'entity' and name in parents:
                parents[name].add(path.parent.relative_to(root).as_posix())
    result = {}
    for name, line in clones:
        if len(parents[name]) != 1:
            raise ValueError('父实体缺失或分布在多个目录 ' + name + ' ' + str(sorted(parents[name])))
        relative = next(iter(parents[name])) + '/' + Path(ASSET).name
        if relative.casefold() in sources:
            raise ValueError('克隆文件会覆盖宿主 ' + relative)
        result.setdefault(relative, []).append(line)
    del files[ASSET]
    files.update({path: '\n'.join(lines) for path, lines in result.items()})


def ordinary_window(files, roots):
    """Keep the stock window and insert the 024 reset control beside its model picker."""
    stock = (roots[0] / GUI).read_text('utf-8-sig')
    for root in roots[1:]:
        if (root / GUI).exists() and (root / GUI).read_text('utf-8-sig') != stock:
            raise ValueError('宿主已定制普通改型界面，不能直接覆盖')
    anchor = '''		buttonType = {
			name = "select_model_button"
			position = { x=-61 y=80 }
			quadTextureSprite = "GFX_diplo_filter_entry"
			frame = 2
			buttonFont = "hoi_18mbs"
			buttonText = "SELECT_3D_MODEL"
			Orientation = "CENTER_UP"
		}'''
    if stock.count(anchor) != 1 or 'h4Default' in stock:
        raise ValueError('普通改型窗口结构已变化')
    reset = anchor.replace('select_model_button', 'h4Default').replace('x=-61', 'x=6').replace(
        '"SELECT_3D_MODEL"', '"H4_UI_DEFAULT_ICON"\n\t\t\tpdx_tooltip = "H4_UI_DEFAULT_ICON_TIP"')
    files[GUI] = stock.replace(anchor, anchor.replace('x=-61', 'x=-129') + '\n\n' + reset)
    for lang, label, tooltip in [
        ('simp_chinese', '默认图标', '恢复研究完成时的图标与名称，保留模型。'),
        ('english', 'Default icon', 'Reset the research icon and name, keeping the model.'),
    ]:
        key = 'localisation/replace/h4_cross_l_' + lang + '.yml'
        files[key] += f'\n H4_UI_DEFAULT_ICON:0 "{label}"\n H4_UI_DEFAULT_ICON_TIP:0 "{tooltip}"'


def render_test(plan, bindings, production=()):
    """A conditional inherited native model must be distinguishable from a host duplicate."""
    plan = deepcopy(plan)
    native = [row for row in bindings if row['export_mode'] != 'managed']
    pools = plan['原生池']
    if len(native) > len(pools):
        raise ValueError('原生池与分配记录不一致')
    clones = {}
    for row, pool in zip(native, pools[len(pools)-len(native):]):
        if not row.get('inherited_from') or not pool.get('models'):
            continue
        tag, = pool['countries']
        eq = pool['equipment']
        if row['equipment'] != eq or tag != row['rule']['countries']:
            raise ValueError('原生继承目标不一致')
        for i, parent in enumerate(pool['models']):
            token = sha256(parent.encode()).hexdigest()[:16]
            alias = f'H4F_{tag}_{eq}_{token}_entity'
            clones[alias] = f'entity = {{ clone = "{parent}" name = "{alias}" }}'
            pool['models'][i] = alias
    choices = production_icons_026b2.install_choices(plan, production)
    files = cross_language.render(plan, profile_compiler=compile_profiles, pool_transform=aircraft_pools)
    if choices:
        files['hio4/production_icons.tsv'] = choices
    if clones:
        files[ASSET] += '\n' + '\n'.join(clones.values())
    return files


def export_test(project, destination):
    destination = destination.resolve()
    if destination.exists():
        raise FileExistsError(destination)
    with closing(read_only(project.resolve())) as db:
        state = load(db)
    errors = validate(state)
    if errors:
        raise ValueError(errors[:3])
    roots = retained(state['project'])
    if len(roots) != 2:
        raise ValueError('B-2 实验需要游戏和宿主目录')
    options = dict(scope='project', mode='enhanced', standalone=False, name=state['project']['mod_name'],
                   version=VERSION, author='', intro='026-B DLL 多国实验', cover='', folder='',
                   instructions=False, installer=False)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        result = export_mod(state, Path(tmp) / 'scratch', dict(options, version='0.9.26'))
        source = Path(result['path'])
        plan = appearance.compile_input(source / 'equipment.txt', allow_cross=True)
        bindings = json.loads((source / 'bindings.json').read_text('utf8'))
        model_first(plan, bindings, state)
        textures = separate_textures(plan['跨国'], bindings, roots)
        if not plan['跨国']['deployments']:
            raise ValueError('没有 026 联动卡')
        production = production_icons_026b2.choices(state['project'],plan['跨国'],roots)
        files = render_test(plan, bindings, production)
        split_assets(files, roots)
        ordinary_window(files, roots)
        dependencies = ' '.join(map(quoted, result['dependencies']))
        if dependencies:
            files['descriptor.mod'] += '\ndependencies={ ' + dependencies + ' }'
        stage = Path(tmp) / 'export'
        mod = stage / 'mod' / FOLDER
        for rel, source_dds in textures.items():
            path = mod / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_dds, path)
        for rel, text in files.items():
            path = mod / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text.rstrip('\n') + '\n', 'utf8', newline='\n')
        delivery(stage, mod, options)
        pointer = stage / 'plugins/HIO4Names/cross_26.txt'
        pointer.parent.mkdir(parents=True)
        pointer.write_text((destination / 'mod' / FOLDER / 'hio4').as_posix() + '\n', 'utf8')
        shutil.copyfile(source / 'equipment.txt', stage / 'equipment.txt')
        for name, obj in [('appearance.json', plan), ('bindings.json', bindings), ('production_icons.json', production)]:
            (stage / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), 'utf8')
        # Retain skipped rows and deliberate native warnings from the manager.
        promoted = {(r['uid'],r['equipment']) for r in bindings
                    if r['export_mode']=='managed' and r['icon_issue']}
        with (source / 'issues.csv').open(encoding='utf-8-sig', newline='') as f:
            issues = list(csv.reader(f))
        with (stage / 'issues.csv').open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.writer(f)
            for issue in issues:
                if issue[-1] == '原生模型和图标，停用名称联动':
                    continue
                if issue[-1] == '仅导出模型' and (issue[2],issue[4]) in promoted:
                    issue[-1] = '保留模型和名称，图标沿用游戏'
                writer.writerow(issue)
        finish_export(stage, destination)
    return destination / 'mod' / FOLDER


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(export_test(args.project, args.destination))
