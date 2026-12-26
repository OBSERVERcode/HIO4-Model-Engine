"""B-2f manager export. Keep B-2e and its projects reproducible."""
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

VERSION = '0.9.26-B-2f'
from datetime import datetime
from local_mod import identity
from selection_026b2f import selection


def export_test(project, destination):
    with closing(read_only(project.resolve())) as db:
        state = load(db)
    options = dict(scope='project', mode='enhanced', standalone=False, name=state['project']['mod_name'],
                   version=VERSION, author=state['project'].get('author',''), intro='', cover=None, folder='',
                   instructions=False, installer=False)
    return export_state(state, destination, options)


def export_state(state, destination, options):
    destination=destination.resolve()
    if destination.exists():
        raise FileExistsError(destination)
    if (options['scope']!='project' or options['mode']!='enhanced' or options['standalone']
            or options['installer']):
        raise ValueError('B-2f 实验使用整个项目、插件增强、引用来源，不包含通用安装工具')
    key=identity(state['project'])
    errors = validate(state)
    if errors:
        raise ValueError(errors[:3])
    roots = retained(state['project'])
    if len(roots) != 2:
        raise ValueError('B-2 实验需要游戏和宿主目录')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        result = export_mod(state, Path(tmp) / 'scratch', dict(options, version='0.9.26',cover='',folder='',instructions=False), _input=True)
        source = Path(result['path'])
        plan = appearance.compile_input(source / 'equipment.txt', allow_cross=True)
        bindings = json.loads((source / 'bindings.json').read_text('utf8'))
        model_first(plan, bindings, state)
        generated = source/'mod'/key
        textures = separate_textures(plan['跨国'], bindings, [*roots,generated])
        for image in (generated/'gfx/interface/equipmentdesigner/mmp_auto').glob('*.dds'):
            textures[image.relative_to(generated).as_posix()]=image
        if not plan['跨国']['deployments']:
            raise ValueError('没有 026 联动卡')
        production = production_icons_026b2.choices(state['project'],plan['跨国'],roots)
        files = render_test(plan, bindings, production)
        counts = selection(files, bindings, plan, state['project'])
        split_assets(files, roots)
        inherited_icons(files, bindings)
        ordinary_checkbox(files, roots)
        dependencies = ' '.join(map(quoted, result['dependencies']))
        if dependencies:
            files['descriptor.mod'] += '\ndependencies={ ' + dependencies + ' }'
        stage = Path(tmp) / 'export'
        mod = stage / 'mod' / key
        for rel, source_dds in textures.items():
            path = mod / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source_dds, path)
        for rel, text in files.items():
            path = mod / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text.rstrip('\n') + '\n', 'utf8', newline='\n')
        delivery(stage, mod, options)
        (stage/'selection.json').write_text(json.dumps(counts,indent=2),'utf8')
        pointer = stage / 'plugins/HIO4Names/cross_26.txt'
        pointer.parent.mkdir(parents=True)
        pointer.write_text((destination / 'mod' / key / 'hio4').as_posix() + '\n', 'utf8')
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
        from designer_blueprints import export_blueprints
        blueprint_info={}
        export_blueprints(stage,mod,state['project'],bindings,blueprint_info)
        finish_export(stage, destination)
    warnings = [f'{len(promoted)} 条分配保留模型和名称，缺失图标沿用游戏。详见异常清单。'] if promoted else []
    return dict(path=str(destination),enhanced=True,preview=False,scope='project',installer=False,
                dependencies=result['dependencies'],selection=counts,warnings=warnings+blueprint_info.get('warnings',[]),
                blueprints=blueprint_info.get('blueprints',0))


def publish(state, folder, options, preview):
    if preview:
        with TemporaryDirectory() as scratch:
            result=export_state(state,Path(scratch)/'preview',options)
            result.pop('path')
            result['preview']=True
            return result
    return export_state(state,folder/('B2f_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')),options)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    print(export_test(args.project, args.destination))
