"""Isolated B-2c manager export. Keep the B-2/B-2a/B-2b exporter unchanged."""
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import csv
import json
import shutil

from export_026b2 import (GUI, appearance, delivery, export_mod, finish_export,
                         load, model_first, ordinary_window, production_icons_026b2,
                         quoted, read_only, render_test, retained, separate_textures,
                         split_assets, validate)

VERSION = '0.9.26-B-2c'
FOLDER = 'H4_Cross_026_B2C'


def ordinary_checkbox(files, roots):
    """Reuse the installed game's model picker control and localization."""
    ordinary_window(files, roots)
    reference = (roots[0] / 'interface/tank_designer_view.gui').read_text('utf-8-sig')
    model = 'name = "equipment_select_model"'
    section = 'containerWindowType = {'
    start = reference.index('name = "best_match_window"', reference.index(model))
    block = reference[reference.rindex(section, 0, start):reference.index(section, start)].rstrip()
    for key in ('best_match_button', 'best_match_text', 'USE_DEFAULT_MODEL_IN_EQUIPMENT_DESIGNER'):
        if key not in block:
            raise ValueError('当前版本默认型号窗口不完整 ' + key)
    gui = files[GUI]
    if gui.count(model) != 1 or 'best_match_window' in gui or block.count('{') != block.count('}'):
        raise ValueError('普通改型默认型号窗口结构已变化')
    grid = gui.index('name = "grid_container"', gui.index(model))
    position = gui.rindex(section, gui.index(model), grid)
    if 'name ="3d_view"' not in gui[gui.index(model):position]:
        raise ValueError('未找到普通改型 3D 窗口')
    files[GUI] = gui[:position] + block + '\n\n\t\t\t' + gui[position:]


def inherited_icons(files, bindings):
    """Only an observed native alias may allow its own texture. No new link."""
    table = {}
    assets = '\n'.join(v for k, v in files.items() if k.endswith('.asset'))
    pools = '\n'.join(v for k, v in files.items() if k.endswith('.txt'))
    for row in bindings:
        if row['export_mode'] != 'native' or not row.get('inherited_from'):
            continue
        rule = row['rule']
        models = rule.get('native_models', '').split()
        textures = rule.get('native_icons', '').split()
        if len(models) != 1 or len(textures) != 1:
            continue
        token = sha256(models[0].encode()).hexdigest()[:16]
        alias = f"H4F_{rule['countries']}_{row['equipment']}_{token}_entity"
        if f'name = "{alias}"' not in assets or not any(
                alias in line and textures[0] in line for line in pools.splitlines()):
            raise ValueError('原生模型与图标没有对应导出池 ' + alias)
        if table.setdefault(alias, textures[0]) != textures[0]:
            raise ValueError('同一原生继承实体存在不同图标 ' + alias)
    if table:
        files['hio4/inherited_icons.tsv'] = '\n'.join(
            key + '\t' + value for key, value in sorted(table.items()))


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
    options = dict(scope='project', mode='enhanced', standalone=False, name=state['project']['mod_name'] + ' [B-2c]',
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
        inherited_icons(files, bindings)
        ordinary_checkbox(files, roots)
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
