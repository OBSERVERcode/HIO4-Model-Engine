"""Multi-work export. Compile the same B-2f pools before isolating public keys."""
import csv
import json
import re
import shutil
from collections import defaultdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from export_026b2 import (appearance, delivery, export_mod, finish_export, model_first,
                         production_icons_026b2, quoted, render_test, retained,
                         separate_textures, split_assets)
from export_026b2c import ordinary_checkbox, inherited_icons
from selection_026b2f import selection
from local_mod import identity
from utt_stages import native_production_title


def numbered(files, plan, key, defaults):
    """Names are independent of playset order. Keep the B-2f parser's key shapes."""
    def digest(name):
        return sha256((key + '/' + name).encode()).hexdigest()[:16]

    codes, models = {}, {}
    safe = defaultdict(set)
    data = plan['跨国']
    for row in data['deployments']:
        model = data['models'][row['model']]
        eq = row['equipment']
        old = f"H4X_{model['origin']}_{row['model']}_{eq}"
        code = f"H4X_{key[3:]}_{digest(old)}_{eq}"
        codes[old] = code
        alias = 'H4M_' + code + '_entity'
        if len(alias) > 180:
            raise ValueError('实体标识过长 ' + eq)
        models[alias] = model['entity']
        # The research view has no visible card list. Never grant a conditional
        # model there (including DLC and ideology gates) from file order alone.
        if set(row) <= {'equipment','countries','model','priority','country_first','link',
                        'follow','protect','override_name','icon_priority','name_key'}:
            for tag in row.get('countries', ['*']):
                safe[tag].add(alias)
    if len(set(codes.values())) != len(codes):
        raise ValueError('作品内实体编号冲突')
    result = {}
    for rel, content in files.items():
        rel = rel.replace('h4_cross', key)
        content = re.sub(r'^ H4_CROSS_26:.*\n', '', content, flags=re.M)
        content = re.sub(r'H4X_\w+?(?=_entity\b|:)', lambda m: codes.get(m[0], m[0]), content)
        content = re.sub(r'(H4F_\w+_)([a-f0-9]{16})(?=_entity\b)',
                         lambda m: m[1]+digest(m[0]), content)
        result[rel] = content.replace('h4_b2_air/', key + '/')
    stamp, *owners = result['hio4/owners.tsv'].splitlines()
    if defaults:
        for line in owners:
            tag, profile = line.split()
            indices = defaultdict(int)
            selected = {}
            for card in result['hio4/'+profile+'.tsv'].splitlines():
                eq, family, _, alias, tex, *_ = card.split('\t')
                if alias not in models:
                    raise ValueError('未登记的作品型号 '+alias)
                if alias in safe[tag] or alias in safe['*']:
                    i = indices[eq]
                    # Only the production label changes. Research, preview
                    # texture and the designer's selected model remain linked.
                    title = int(not native_production_title(family,eq))
                    selected.setdefault(eq, f'{eq}\t{i}\t{i}\t-1\t{title}\t{tex}')
                indices[eq] += 1
            if selected:
                result['hio4/stages_'+profile+'.tsv'] = '\n'.join(selected.values())
    return result, stamp, models


def read_issues(src):
    # cross_export only creates this optional file when there are issues.
    path = src/'异常清单.csv'
    if not path.exists():
        return [['来源国','名称','型号 UID','实体','装备','分配条件','原图标','原因','处理']]
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.reader(f))


def publish(state, folder, options, preview):
    if options['scope'] != 'project' or options['installer']:
        raise ValueError('0.9.27 F3 需要整个项目，开发阶段请关闭附带安装工具')
    project = state['project']
    key = identity(project)
    controls = project.get('plugin_controls', {})
    defaults = controls.get('provide_defaults', True)
    with TemporaryDirectory(dir=folder) as work:
        work = Path(work)
        # Authoring inputs and the independent resource closure are produced
        # by the regular manager. Never copy its legacy pools or metadata.
        review = {} if preview else None
        result = export_mod(state, work/'input', dict(options, folder='', cover='', instructions=False),
                            _input=True, _review=review)
        src = Path(result['path'])
        plan = appearance.compile_input(src/'equipment.txt', allow_cross=True)
        bindings = json.loads((src/'bindings.json').read_text('utf8'))
        model_first(plan, bindings, state)
        if not plan['跨国']['deployments']:
            raise ValueError('此版本至少需要一项增强模型分配')
        stage = work/'result'
        mod = stage/'mod'/key
        mod.mkdir(parents=True)
        raw = src/'mod'/key
        if options['standalone']:
            manifest = json.loads((src/'resource_manifest.json').read_text('utf8'))
            for rel, expected in manifest.items():
                if Path(rel).name in ('zzzz_'+key+'.asset','zzzz_'+key+'.txt') or Path(rel).name.startswith(key+'_l_'):
                    continue
                path = raw/rel
                if sha256(path.read_bytes()).hexdigest() != expected:
                    raise ValueError('资源清单不匹配 '+rel)
                (mod/rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, mod/rel)
        else:
            from physical_scene import deliver
            deliver(state, {r.get('model_uid') or r['uid'] for r in bindings if r['export_mode']!='icons'}, mod)
        roots = retained(project)
        sources = list(roots)
        if not options['standalone']:
            from independent_assets import folder as source_folder
            for s in state['sources']:
                if s.get('root_path') and (p:=source_folder(s['root_path'])).is_dir() and p not in sources:
                    sources.append(p)
        sources.append(mod)
        textures = separate_textures(plan['跨国'], bindings, sources)
        production = production_icons_026b2.choices(project, plan['跨国'], roots)
        files = render_test(plan, bindings, production)
        if preview:
            from cross_export import review_plan
            result['entries'] = review_plan(state, list(zip(bindings, review.pop('tags'), strict=True)),
                                             plan=plan, **review)
        counts = selection(files, bindings, plan, project)
        split_assets(files, sources)
        inherited_icons(files, bindings)
        ordinary_checkbox(files, roots)
        files, stamp, models = numbered(files, plan, key, defaults)
        from titles_027f3 import compile_titles
        titles=compile_titles(state,files,key) if defaults else {}
        deps = result['dependencies']
        if deps:
            files['descriptor.mod'] += '\ndependencies={ '+' '.join(map(quoted,deps))+' }'
        files['hio4/manifest.json'] = json.dumps(dict(
            type='HIO4ModelPlugin', schema_version=1, minimum_plugin_version='0.9.27',
            requires_plugin=False, native_fallback=True, id=key, name=options['name'],
            dependencies=deps, stamp=stamp, models=models, provide_defaults=defaults,
            production_titles=titles,protocol='B2F1'), ensure_ascii=False, indent=2)
        for rel, path in textures.items():
            dst = mod/rel.replace('h4_b2_air/', key+'/')
            dst.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(path,dst)
        for rel, text in files.items():
            dst = mod/rel
            dst.parent.mkdir(parents=True,exist_ok=True)
            with dst.open('x',encoding='utf8',newline='\n') as stream:
                stream.write(text.rstrip('\n')+'\n')
        from host_links_027f import snapshots
        snapshots(stage,state,bindings,options)
        delivery(stage,mod,options)
        if options['instructions']:
            (stage/'安装说明.txt').write_text('仅上传 mod/'+key+'。国家池可单独使用。增强功能需另装 0.9.27 F3 通用插件，所有作品共用。依赖作品先启用。','utf-8-sig')
        for name,data in [('appearance',plan),('bindings',bindings),('selection',counts),('production_icons',production)]:
            (stage/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
        shutil.copyfile(src/'equipment.txt',stage/'equipment.txt')
        if options['standalone']:
            resources={p.relative_to(mod).as_posix():sha256(p.read_bytes()).hexdigest()
                       for p in sorted(mod.rglob('*')) if p.is_file() and p.relative_to(mod).parts[0] in ('gfx','interface','localisation','sound')}
            (stage/'resource_manifest.json').write_text(json.dumps(resources,indent=2),'utf8')
        issues = read_issues(src)
        with (stage/'异常清单.csv').open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            for row in issues:
                if row[-1]=='原生模型和图标，停用名称联动':
                    continue
                if row[-1]=='仅导出模型':
                    row[-1]='保留模型，缺图沿用游戏'
                writer.writerow(row)
        missing = sum(bool(row.get('icon_issue')) for row in bindings)
        result['warnings'] = [w for w in result['warnings'] if '条分配缺图，仅导出模型' not in w]
        if missing:
            result['warnings'].append(f'{missing} 条分配缺图，保留模型并沿用游戏图标。详见异常清单。')
        result['native_fallbacks'] = sum(bool(r.get('fallback_reason')) and r['export_mode']!='managed'
                                         and not r.get('icon_issue') for r in bindings)
        if options['standalone']:
            result['assets']['files'] = len(resources)
        result.pop('path')
        if not preview:
            dest = folder/('Multi_027F_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
            finish_export(stage,dest)
            result['path']=str(dest)
        result.update(preview=preview,enhanced=True,selection=counts,protocol='027F',work_id=key,production_titles=len(titles),
                      managed=len(plan['跨国']['deployments']),native=len(plan['原生池']))
        return result
