"""B-2d manager export. Keep B-2c and its projects reproducible."""
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import csv
import json
import shutil

from export_026b2 import (appearance, delivery, export_mod, finish_export, load, model_first,
                         production_icons_026b2, quoted, read_only, render_test, retained,
                         separate_textures, split_assets, validate)
from export_026b2c import ordinary_checkbox, inherited_icons

VERSION = '0.9.26-B-2d'
FOLDER = 'H4_Cross_026_B2D'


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
    options = dict(scope='project', mode='enhanced', standalone=False, name=state['project']['mod_name'] + ' [B-2d]',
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
