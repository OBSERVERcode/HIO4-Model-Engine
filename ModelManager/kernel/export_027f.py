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
from utt_stages import native_production_title, textures as tech_texture


def numbered(files, plan, key, defaults, platform_icon, *, stems=None, prefix=None):
    """Names are independent of playset order. Keep the B-2f parser's key shapes."""
    from semantic_assets import Names, clean
    stems=stems or {}
    names=Names()
    inherited={}
    def inherited_alias(match):
        old=match[0]
        if old not in inherited:
            inherited[old]=names.take(clean(match[1]),head=(prefix or 'MMP')+'_',budget=166)
        return 'H4F_'+inherited[old]

    codes, models = {}, {}
    safe = defaultdict(set)
    data = plan['跨国']
    for row in data['deployments']:
        model = data['models'][row['model']]
        eq = row['equipment']
        old = f"H4X_{model['origin']}_{row['model']}_{eq}"
        if old not in codes:
            stem=stems.get(row['model']) or clean(model['entity'].removesuffix('_entity')) or 'Model'
            codes[old]=names.take(stem,head='H4X_'+key[3:]+'_',tail='_'+eq,budget=169)
        code = codes[old]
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
        content = re.sub(r'H4F_(\w+)_([a-f0-9]{16})(?=_entity\b)', inherited_alias, content)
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
                if eq not in selected and (alias in safe[tag] or alias in safe['*']):
                    i = indices[eq]
                    # Keep the model indices independent of blank production art.
                    platform = native_production_title(family,eq)
                    title = int(not platform)
                    art = (platform_icon(tag, eq) or '-') if platform else tex
                    selected[eq] = f'{eq}\t{i}\t{i}\t-1\t{title}\t{art}'
                indices[eq] += 1
            if selected:
                result['hio4/stages_'+profile+'.tsv'] = '\n'.join(selected.values())
    return result, stamp, models


def read_issues(src):
    # cross_export only creates this optional file when there are issues.
    path = src/'issues.csv'
    if not path.exists():
        return [['来源国','名称','型号 UID','实体','装备','分配条件','原图标','原因','处理']]
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.reader(f))


def publish(state, folder, options, preview):
    if options['scope'] != 'project' or options['installer']:
        raise ValueError('0.9.27 F3.1 需要整个项目，开发阶段请关闭附带安装工具')
    project = state['project']
    key = identity(project)
    controls = project.get('plugin_controls', {})
    defaults = controls.get('provide_defaults', True)
    with TemporaryDirectory(dir=folder) as work:
        work = Path(work)
        # Authoring inputs and the independent resource closure are produced
        # by the regular manager. Never copy its legacy pools or metadata.
        review = {} if preview else None
        result = export_mod(state, work/'input', dict(options, folder='', cover='', instructions=False,_semantic_input=True),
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
        trace = result.pop('_trace')
        manifest = json.loads((src/'resource_manifest.json').read_text('utf8'))
        for rel, expected in manifest.items():
            if Path(rel).name in ('zzzz_'+key+'.asset','zzzz_'+key+'.txt') or Path(rel).name.startswith(key+'_l_'):
                continue
            path = raw/rel
            if sha256(path.read_bytes()).hexdigest() != expected:
                raise ValueError('资源清单不匹配 '+rel)
            (mod/rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, mod/rel)
        roots = retained(project)
        sources = [mod]
        textures = separate_textures(plan['跨国'], bindings, sources) if options['standalone'] else {}
        gfx = production_icons_026b2.sprites(roots)
        tiers = production_icons_026b2.host_tiers(project)
        production = production_icons_026b2.choices(project, plan['跨国'], roots, gfx=gfx, tiers=tiers)
        platforms = []
        # retained() lists the base game first. Validate the winning host file first.
        priority_roots = roots[::-1]
        def platform_icon(tag, eq):
            tech = tiers.get(eq, {}).get('technology')
            path = tech_texture(priority_roots, gfx, tech, tag)
            platforms.append(dict(tag=tag,equipment=eq,technology=tech,path=path or '-'))
            return path

        files = render_test(plan, bindings, production)
        if preview:
            from cross_export import review_plan
            result['entries'] = review_plan(state, list(zip(bindings, review.pop('tags'), strict=True)),
                                             plan=plan, **review)
        from filter_tiers import policy
        tiers_filter = policy(state)
        counts = selection(files, bindings, plan, project, tier_policy=tiers_filter)
        if tiers_filter is not None:
            counts['scoped_equipment']=len(tiers_filter['eligible'])
            (stage/'filter_tiers.json').write_text(json.dumps(tiers_filter,ensure_ascii=False,indent=2),'utf8')
            result['warnings'].append('分档与 II 级分类屏蔽需要 0.9.27 F5.1 插件。F3.1 保留候选，不执行本作品的分档屏蔽。')
        split_assets(files, sources)
        inherited_icons(files, bindings)
        ordinary_checkbox(files, roots)
        from semantic_assets import card_stems
        from owned_assets import namespace
        prefix=namespace(project)
        files, stamp, models = numbered(files, plan, key, defaults, platform_icon,
                                       stems=card_stems(state,bindings),prefix=prefix)
        # Stage-only DDS files also need ownership checks, but never extra designer cards.
        from independent_assets import digest
        paths = [c['path'] for c in production if c['status']=='add']
        paths.extend(c['path'] for c in platforms if c['path']!='-')
        for rel in dict.fromkeys(paths):
            if not rel.lower().startswith('gfx/') or '..' in Path(rel).parts or ':' in rel:
                raise ValueError('生产图标路径无效 '+rel)
            src_icon = next(root/rel for root in reversed(roots) if (root/rel).is_file())
            icon_digest = digest(src_icon)
            if trace['reference']:
                if trace['inputs'].setdefault(rel,icon_digest)!=icon_digest:
                    raise ValueError('生产图标同路径内容冲突 '+rel)
            elif (mod/rel).exists():
                if digest(mod/rel)!=icon_digest:
                    raise ValueError('生产图标同路径内容冲突 '+rel)
            else:
                (mod/rel).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src_icon,mod/rel)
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
        from owned_assets import isolate
        result['assets'].update(isolate(stage,mod,state,bindings,plan,trace=trace))
        result['warnings'].extend(result['assets']['name_audit']['warnings'])
        if n:=result['assets']['name_audit']['material_review']:
            result['warnings'].append(f'{n} 处依赖网格的内嵌材质不在同目录，需实机复核。详见 resource_map.json 的 material_review。')
        from designer_blueprints import export_blueprints
        export_blueprints(stage,mod,project,bindings,result)
        snapshots(stage,state,bindings,options)
        delivery(stage,mod,options)
        if options['instructions']:
            version='F5.1' if tiers_filter is not None else 'F3.1'
            (stage/'installation.txt').write_text('仅上传 mod/'+key+'。国家池可单独使用。增强功能需另装 0.9.27 '+version+' 通用插件，所有作品共用。依赖作品先启用。','utf-8-sig')
        for name,data in [('appearance',plan),('bindings',bindings),('selection',counts),
                          ('production_icons',production),('platform_icons',platforms)]:
            (stage/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
        shutil.copyfile(src/'equipment.txt',stage/'equipment.txt')
        issues = read_issues(src)
        with (stage/'issues.csv').open('w',encoding='utf-8-sig',newline='') as f:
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
        result.pop('path')
        if not preview:
            dest = folder/('Multi_027F_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
            finish_export(stage,dest)
            result['path']=str(dest)
        result.update(preview=preview,enhanced=True,selection=counts,protocol='027F',work_id=key,protocol_id=key,production_titles=len(titles),
                      managed=len(plan['跨国']['deployments']),native=len(plan['原生池']))
        return result
