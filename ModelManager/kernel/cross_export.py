"""Saved global model library -> B cross-country input and a 0.9.27 workshop Mod."""
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import csv
from hashlib import sha256
import json
import re
import tempfile

from auto_weights import assign_recipients
from hio4_core import calculate_numbers, validate
from plugin_export import finish_export, appearance, card_id, card_settings, config, export, quoted

FIELDS = {'countries':'国家','groups':'国家组','exclude':'排除','ideologies':'意识形态',
          'cultures':'图形文化','sub_units':'子单位'}


def words(value):
    return [w for w in re.split(r'[\s,，、]+', value.strip()) if w]


def key(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9_]+',value):
        raise ValueError('无效的标识符 '+str(value))
    return value


def conditions(rule):
    bits=[]
    scope=rule.get('scope','countries')
    if scope!='countries':
        bits.append('作用域 = '+key(scope))
    for field,label in FIELDS.items():
        values=words(rule.get(field,''))
        if values:
            if field in ('countries','exclude') and 'GEN' in values:
                raise ValueError('GEN 是通用库，全球分配请选择 default')
            bits.append(label+' = { '+' '.join(key(v) for v in values)+' }')
    trigger=rule.get('limit','').strip()
    if trigger:
        # Reject escapes from the limit block even if later syntax would balance the braces.
        depth=0
        for match in re.finditer(r'"(?:\\.|[^"\\\n])*"|#[^\n]*|[{}"]',trigger):
            token=match[0]
            if token=='"':raise ValueError('limit 引号未闭合')
            if token=='{':depth+=1
            if token=='}':depth-=1
            if depth<0:raise ValueError('limit 多余的 }')
        if depth:raise ValueError('limit 缺少 }')
        bits.append('限制 = {\n'+trigger+'\n}')
    return ' '.join(bits)


def automatic_header(source):
    """Remove legacy pool weights. Leave nested trigger expressions and quoted text intact."""
    tokens = [m for m in re.finditer(r'#[^\n]*|"(?:\\.|[^"\\])*"|[{}=]|[^#"\s{}=]+',source)
              if not m[0].startswith('#')]
    depth = start = 0
    parts = []
    for i, token in enumerate(tokens):
        key = token[0]
        if key == '{':depth += 1
        elif key == '}':depth -= 1
        elif (depth == 1 and key in ('权重','模型权重','图标权重','weight','models_weight','icons_weight')
              and i+2<len(tokens) and tokens[i+1][0]=='=' and tokens[i+2][0] not in ('{','}','=')):
            parts.append(source[start:token.start()])
            start = tokens[i+2].end()
    return ''.join(parts)+source[start:]


def shared_header(project):
    # Display names stay in the project. Only validated IDs and tags enter the compiler.
    groups=project.get('country_groups',{})
    if not isinstance(groups,dict):raise ValueError('项目国家组格式无效')
    lines=[automatic_header(project.get('cross_native','')).strip()]
    seen=set()
    for uid,row in groups.items():
        if not isinstance(uid,str) or not re.fullmatch(r'grp_[a-z0-9_]{1,60}',uid) or not isinstance(row,dict):
            raise ValueError('国家组标识无效')
        name,tags=row.get('name'),row.get('tags')
        if not isinstance(name,str) or not name.strip() or len(name)>60 or name.strip().casefold() in seen:
            raise ValueError('国家组名称为空、过长或重复')
        seen.add(name.strip().casefold())
        if (not isinstance(tags,list) or not tags or any(not isinstance(t,str) or t=='GEN' or
                not re.fullmatch(r'[A-Z][A-Z0-9]{2}',t) for t in tags) or len(set(tags))!=len(tags)):
            raise ValueError('国家组成员为空、重复或无效 '+name)
        lines.append('国家组 = { ID = '+uid+' 国家 = { '+' '.join(tags)+' } }')
    return '\n'.join(lines).strip()


def parse_header(project):
    header=shared_header(project)
    if not header:return {}
    with tempfile.TemporaryDirectory() as temp:
        entry=Path(temp)/'groups.txt'
        entry.write_text(header,'utf8')
        tree=appearance.parse(entry)
        if any(not re.fullmatch(r'(国家组|原生池)\d+',k) for k in tree):
            raise ValueError('公共规则只能填写国家组与原生池')
        # Validate a group-only header by appending a disposable native pool.
        entry.write_text(header+'\n原生池={作用域=default 装备=check 模型=check_entity}','utf8')
        return appearance.compile_input(entry,allow_cross=True)['跨国']['groups']


def validate_sharing(state):
    from cross_language import roots, V26
    groups=parse_header(state['project'])
    def check(rule):
        if not isinstance(rule,dict) or type(rule.get('enabled',True)) is not bool:
            raise ValueError('无效的共享规则')
        if not rule.get('enabled',True):return
        mode=rule.get('mode','managed')
        if mode not in ('managed','native','icons','models'):raise ValueError('未知分配模式')
        for field in (*FIELDS,'equipment','limit','icon','native_models','native_icons'):
            if not isinstance(rule.get(field,''),str):raise ValueError('字段格式无效 '+field)
        conditions(rule)
        target={}
        if rule.get('scope')!='countries':target['scope']=key(rule.get('scope'))
        for field in (*FIELDS,'equipment'):
            entries=words(rule.get(field,''))
            if not entries:continue
            if len(entries)!=len(set(entries)):raise ValueError('列表成员重复 '+field)
            for item in entries:
                V26['token'](item,V26['TAG'] if field in ('countries','exclude') else V26['KEY'])
            if field in ('countries','groups','exclude'):target[field]=entries
        roots(target,groups)
        if mode!='managed':native_assets(rule,mode,'check_entity','GFX_check')
    seen=set()
    for d in state['deployments']:
        if d.get('deleted'):continue
        item=(d['model_uid'],d['game_tag'])
        if item in seen:raise ValueError('重复使用国家 '+item[1])
        seen.add(item)
        if d.get('cross'):
            if not isinstance(d['cross'],dict) or d['cross'].keys() & {'countries','scope','groups','exclude'}:
                raise ValueError('单国引用不能改变接收范围')
            check(dict(d['cross'],scope='countries',countries=item[1]))
    for model in state['models']:
        if model.get('deleted'):continue
        for rule in model.get('cross_rules',[]):check(rule)


def native_assets(rule,mode,entity,icon):
    parts=[]
    for kind,default in [('models',entity),('icons',icon)]:
        if mode not in ('native',kind):continue
        values=words(rule.get('native_'+kind,'')) or [default]
        for value in values:
            if (not value or value=='原版' or '..' in value or
                not re.fullmatch(r'[A-Za-z0-9_.-]+|gfx/[A-Za-z0-9_./-]+\.dds',value)):
                raise ValueError('请指定原生资源 '+kind+' · '+str(value))
        parts.append(kind+' = { '+' '.join(values)+' }')
    return ' '.join(parts)


def patch_dependencies(project,models,audit):
    from hio4_source_relinks import host_mod_name
    from hio4_portable import workshop_host
    opts=project.get('model_import') or {}
    kind=opts.get('host_kind','vanilla')
    names=[]
    if kind=='utt':names.append('Ultimate Tech Tree: New Horizons 3.0')
    elif kind in ('kr','rt56','tech60'):names.append(workshop_host(kind)[0])
    elif kind!='vanilla':raise ValueError('通用补丁需要选择内置项目依赖')
    warnings=set()
    used={uid for row in audit for uid in (row.get('uid'),row.get('model_uid')) if uid}
    for uid in sorted(used):
        model=models.get(uid,{})
        recipe=model.get('source_recipe') or {}
        source=recipe.get('source_path')
        if not source:continue
        path=Path(source)
        if path.name.lower()=='gfx':path=path.parent
        if not path.is_dir():raise ValueError('缺少型号来源，请重新连接 '+str(path))
        if model.get('source_inventory',{}).get('status')=='blocked':
            raise ValueError('模型资源不完整 '+model.get('source_entity',uid))
        if recipe.get('scene'):continue
        name=host_mod_name(path)
        if name:names.append(name)
        elif not (path/'hoi4.exe').is_file() and not (path/'hoi4').is_file():
            warnings.add('未识别到来源 Mod 描述文件，请确保游戏能读取 '+path.name+' 中的资源')
    return list(dict.fromkeys(names)),sorted(warnings)


def mapping_note(project,missing):
    from hio4_tier_plan import catalog,host,identity
    table=catalog(host(project))
    notes=[]
    for role,slot in sorted(missing.items()):
        mode=slot.get('mode')
        if mode=='ambiguous':
            options=[identity(t) for t in table.get(role,{}).get('tiers',[]) if t['year']==slot['year']]
            notes.append(f"{role} 在 {slot['year']} 年有多个档位，请在型号的科技年份中选择 "+'、'.join(options))
        elif mode=='invalid':notes.append(role+' 的指定档位已失效，请重新选择')
        elif mode=='early':notes.append(role+' 早于首个档位或缺少服役年，请核对')
        elif table.get(role,{}).get('special'):notes.append(role+' 的特殊项目产出未能唯一核实，请检查宿主文件及分支条件')
        else:notes.append(role+' 无可用目标档位，请检查定位')
    return '保留在项目中，本次未导出。'+('。'.join(notes) or '请检查型号的游戏定位')


def review_plan(state, audited, omitted, active, plan, numbers):
    """Use the compiled decisions. Only direct deployments can own country-specific tier pins."""
    from hio4_tier_plan import catalog, host, identity
    profile=host(state['project'])
    table=catalog(profile)
    entries=[]

    def choice(uid,tag,role,slot=None):
        if not role or not tag or tag not in active[uid]:return None
        pin=active[uid][tag].get('tech_choices',{}).get(profile,{}).get(role,'')
        if not pin and slot is None:return None
        year=(slot or {}).get('year')
        tiers=table.get(role,{}).get('tiers',[])
        options=list(dict.fromkeys(identity(t) for t in tiers if not year or t['year']==year))
        if pin or options:
            return dict(tag=tag,host=profile,role=role,pin=pin,options=options)

    def add(uid,origin,name,entity,scope,mode,eq='',reason='',role='',**detail):
        entries.append(dict(uid=uid,number=numbers.get(uid),origin=origin,name=name,entity=entity,
                            scope=scope,mode=mode,equipment=eq,reason=reason,role=role,**detail))

    # Public header pools precede the generated native rows in the compiled input.
    extra=len(plan['原生池'])-sum(r['export_mode']!='managed' for r,_ in audited)
    if extra<0:raise ValueError('原生池和分配记录不一致')
    for pool in plan['原生池'][:extra]:
        add('','','公共原生池','',json.dumps(pool,ensure_ascii=False),'native',pool['equipment'])
    native=iter(plan['原生池'][extra:])
    for r,tag in audited:
        rule=r['rule']
        role=r.get('role','')
        managed=r['export_mode']=='managed'
        pool={} if managed else next(native)
        entity=r['entity'] if managed else ' '.join(pool.get('models',[]))
        icon=r['icon'] if managed else ' '.join(pool.get('icons',[]))
        add(r['uid'],r['origin'],r['name'],entity,conditions(rule),r['export_mode'],
            r['equipment'],r['fallback_reason'],role,technology=r.get('technology',''),
            inherited_from=r.get('inherited_from',''),inherit_kind=r.get('inherit_kind',''),
            weight=r['weight'],
            iconWeight=r['weight'] if icon else None,
            icon=icon,original_icon=r['icon'] if r['icon_issue'] else '',choice=None if r.get('inherited_from') else choice(r['uid'],tag,role),
            requested=rule.get('mode','managed'),name_key=r.get('name_key') if managed else None,
            projects=[r['project_unlock']] if r.get('project_unlock') else [],
            design={k:r.get('design',{}).get(k,k!='保护输入') for k in
                    ('选模换图','选模换名','保护输入','覆盖原版型号名')} if managed else {})
    for issue,missing,tag in omitted:
        origin,name,uid,entity,_,scope,_,why,note=issue
        picks=[c for role,slot in missing.items() if (c:=choice(uid,tag,role,slot))]
        add(uid,origin,name,entity,scope,'skipped',reason=note,role=' '.join(missing),choices=picks)
    return entries


def workshop_files(plan, final, project, dependencies, enhanced=True, *, bindings=None, sources=None, stems=None, prefix=None):
    """Use the B compiler without its local launcher pointer or shared filenames."""
    from cross_language import render
    files=render(plan)
    from local_mod import identity
    namespace=identity(project)
    patch=final/'mod'/namespace
    meta=patch/'hio4'
    managed=bool(plan['跨国']['deployments'])
    aliases={}
    identities={}
    f3=managed and enhanced and bindings is not None
    if f3:
        # A single project still needs the F3 registry. No research or production
        # stages here. Keep the user's source filters separate from icon links.
        from export_027f import numbered
        from selection_026b2f import selection
        selection(files,bindings,plan,project,source_data=sources)
        policy='hio4/model_filter.ini'
        files[policy]=files[policy].replace('icons=keep','icons=follow')
        files,stamp,identities=numbered(files,plan,namespace,False,None,stems=stems,prefix=prefix)
    elif managed:
        for row in plan['跨国']['deployments']:
            mid,eq=row['model'],row['equipment']
            model=plan['跨国']['models'][mid]
            old='H4X_'+model['origin']+'_'+mid+'_'+eq
            if prefix:
                from semantic_assets import clean,fit
                stem=stems.get(mid) or clean(model['entity'].removesuffix('_entity')) or 'Model'
                code='H4X_'+prefix+'_'+fit(stem,147-len(eq))+'_'+eq
            else:
                code='H4X_'+sha256((namespace+old).encode()).hexdigest()[:20]+'_'+eq
            aliases[old]=code
            identities['H4M_'+code+'_entity']=model['entity']
    def rewrite(match):
        return aliases.get(match[0],match[0])
    for rel,text in files.items():
        if not enhanced and rel.startswith("hio4/"):continue
        path=patch/rel
        if rel=='descriptor.mod':
            text=text.replace('0.9.26','0.9.27')
            text=re.sub(r'^name=.*$',lambda _: 'name='+quoted(project.get('mod_name') or project['name']),text,count=1,flags=re.M)
            if dependencies:text+='\ndependencies={ '+' '.join(map(quoted,dependencies))+' }'
        elif not rel.startswith('hio4/'):
            path=path.with_name(path.name.replace('h4_cross',namespace))
        if rel.endswith('.yml'):
            text=re.sub(r'^ H4_CROSS_26:.*\n','',text,flags=re.M)
            text=re.sub(r'(?<= )H4X_\w+(?=:)|(?<=H4_PICK_)H4X_\w+(?=:)',rewrite,text)
        elif rel.endswith(('.asset','.tsv','.txt')):
            text=re.sub(r'(?<=H4M_)H4X_\w+(?=_entity\b)',rewrite,text)
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text.rstrip('\r\n')+'\n','utf8',newline='\n')
    if managed and enhanced:
        manifest=dict(type='HIO4ModelPlugin',schema_version=1,minimum_plugin_version='0.9.27',
                      requires_plugin=False,native_fallback=True,id=namespace,
                      name=project.get('mod_name') or project['name'],dependencies=dependencies,
                      stamp=(meta/'owners.tsv').read_text('utf8').splitlines()[0],models=identities)
        if f3:
            manifest.update(protocol='B2F1',stamp=stamp,provide_defaults=True)
        (meta/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    (final/'appearance.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),'utf8')
    return patch


def export_cross(state,root,*,all_active=False,preview_only=False,standalone=False,options=None,review=None,_intermediate=False,effects=False,icon_plan=False):
    enhanced=not options or options["mode"]=="enhanced"
    if options:
        project = dict(state['project'], mod_name=options['name'])
        if 'author' in options:
            project['export_settings'] = {**(project.get('export_settings') or {}), 'author':options['author']}
        state = dict(state, project=project)
    from independent_assets import ModelInputs,protect,stage
    if not preview_only:protect(state,root)
    if standalone and not all_active:raise ValueError('独立模式仅适用于项目分配')
    errors=validate(state)
    if errors:raise ValueError('项目校验失败 '+' / '.join(errors[:5]))
    numbers=calculate_numbers(state)
    tags={c['country_uid']:c['source_tag'] for c in state['countries']}
    origins={f['family_uid']:tags[f['country_uid']] for f in state['families'] if not f.get('deleted')}
    active=defaultdict(dict)
    for d in state['deployments']:
        if d.get('deleted') or d.get('enabled') is False:continue
        uid,tag=d['model_uid'],d['game_tag']
        if tag in active[uid]:raise ValueError('重复使用国家 '+tag+' '+uid)
        active[uid][tag]=d
    selected=defaultdict(dict)
    extras=[]
    from hio4_host_profiles import host
    profile=host(state['project'])
    library={}
    skipped=[]
    implicit=set()
    direct={}
    reviewed=[]
    omitted=[]
    for m in state['models']:
        uid=m['model_uid']
        if m.get('deleted') or m['family_uid'] not in origins:continue
        origin=origins[m['family_uid']]
        bindings=active[uid]
        naval=m.get('registration_record',{}).get('类别')=='海军通用池'
        if not ('GEN' in bindings if naval else m.get('enabled')):continue
        library[uid]=m
        shared=any(t not in (origin,'GEN') and (d.get('cross') or {}).get('enabled',True)
                   and (d.get('cross') or {}).get('mode','managed')=='managed' for t,d in bindings.items())
        def place(tag,rule,automatic=False):
            # Ignore legacy per-model overrides without changing the saved source project.
            for field in ('weight','models_weight','icons_weight','iconWeight'):rule.pop(field,None)
            if m.get('host_unmapped'):
                if all_active:
                    entity=m.get('source_entity') or (m.get('source_recipe') or {}).get('entity') or ''
                    skipped.append([origin,m.get('name_zh') or m.get('name_en') or entity,uid,entity,
                        rule.get('equipment',''),conditions(rule),'','当前宿主未映射',
                        '保留在项目中，本次未导出。请在源型号中核对游戏定位和宿主适配'])
                    if preview_only or review is not None:omitted.append((skipped[-1],{},''))
                return
            # Some GEN hulls have a native archetype but no research tier.
            rec=m.get('registration_record',{})
            if naval and rule.get('mode')=='models' and not rule.get('equipment','').strip() and not bindings.get(tag,{}).get('tech_choices',{}).get(profile):
                rule={**rule,'equipment':rec.get('具体装备','')}
            if automatic:implicit.add(id(rule))
            equipment=rule.get('equipment','').strip()
            if equipment:
                if not words(equipment):raise ValueError('装备列表不能为空')
                extras.append((uid,tag,rule))
            else:
                selected[tag].setdefault(uid,[]).append(rule)
        for tag,d in bindings.items():
            rule=d.get('cross') or {}
            if tag=='GEN' or not rule.get('enabled',all_active or shared or tag!=origin):continue
            direct_rule={**rule,'countries':tag}
            direct[id(direct_rule)]=tag
            place(tag,direct_rule,all_active and tag==origin and not rule)
        for rule in m.get('cross_rules',[]):
            if rule.get('enabled') is False:continue
            if not rule.get('scope'):raise ValueError('请选择接收范围')
            place(origin,dict(rule))

    # Compute tiers with all deployments present, without creating persistent country copies.
    models=[{**m,'enabled':True} if m['model_uid'] in library and not m.get('enabled') else m
            for m in state['models']]
    definitions={}
    rows=[]
    audit=[]
    issues=[]
    # Only check known on-disk references. A virtual path can also come from a DLC archive.
    from project_resources import Resources,export_checks
    resources=Resources(state)

    def icon_issue(icon,managed,resource_uid):
        if not icon or icon=='原版':return '无明确图标绑定'
        if not managed and re.fullmatch(r'[A-Za-z0-9_.-]+',icon):return ''
        if not re.fullmatch(r'gfx/[A-Za-z0-9_./-]+\.dds',icon) or '..' in icon:return '图标不是可用的 DDS 路径'
        return resources.icon_issue(icon,resource_uid)

    pending=[]
    inherited_only=set()
    # The v026 compiler takes ASCII tokens ending in _entity. Source graphs
    # can instead contain quoted display names. Only translate roots that the
    # final asset isolation pass will resolve back to actual declarations.
    rebuild = standalone or (bool(options or all_active) and (not _intermediate or (options or {}).get('_semantic_input')))
    compiler_entities={}
    def compiler_entity(value):
        if not rebuild or _intermediate or not isinstance(value,str) or not value:
            return value
        if re.fullmatch(r'[A-Za-z0-9_]{1,150}_entity',value):return value
        if re.search(r'["{}=\x00-\x1f]',value):raise ValueError('无效的来源实体名 '+repr(value))
        token='MMP_SRC_'+sha256(value.encode('utf8')).hexdigest()[:32]+'_entity'
        if compiler_entities.setdefault(token,value)!=value:raise ValueError('来源实体名冲突')
        return token

    inputs=None
    def render_card(card,rule,reason,paired):
        if inputs:card,rule=inputs.bind(card,rule)
        uid=card['uid']
        origin=origins[library[uid]['family_uid']]
        name=card['name']
        eq=key(card['equipment'])
        mode=rule.get('mode','managed')
        weight=card['weight']
        if not re.fullmatch(r'-?\d+(\.\d+)?',weight):raise ValueError('权重无效 '+weight)
        common=f'装备 = {eq} 权重 = {weight} '+conditions(rule)
        entity=card['entity']
        if mode=='managed' or (mode in ('native','models') and not words(rule.get('native_models',''))):
            entity=compiler_entity(entity)
        icon=card['icon']
        if mode not in ('managed','native','models','icons'):raise ValueError('未知分配模式')
        effective=rule
        if paired:
            key(entity)
            mode='native'
            effective={}
            issues.append([origin,name,uid,entity,eq,conditions(rule),icon,paired,'原生模型和图标，停用名称联动'])
        if reason:
            if mode=='managed':
                # Ignore inactive native settings on a managed card.
                key(entity)
                effective={**rule,'native_models':''}
            mode='models'
            issues.append([origin,name,uid,entity,eq,conditions(rule),icon,reason,'仅导出模型'])
        if mode=='managed':
            policy=config(state,'*',eq).get('cross_names')
            if policy:
                switches=('选模换名','保护输入','覆盖原版型号名')
                if not isinstance(policy,dict) or any(type(policy.get(k)) is not bool for k in switches):
                    raise ValueError(eq+' 的跨国名称规则无效，请重新设置')
                card={**card,'design':{**card.get('design',{}),**{k:policy[k] for k in switches}}}
            key(entity)
            common+=' 国家优先 = 是'
            if '覆盖原版型号名' in card.get('design',{}):
                common+=' 覆盖原版型号名 = '+('是' if card['design']['覆盖原版型号名'] else '否')
            title=f'名称 = {{ 简中 = {quoted(name)} 英文 = {quoted(card["en"])} }}'
            if card.get('name_key'):title='名称键 = '+key(card['name_key'])
            for flag,default in [('选模换图',True),('选模换名',True),('保护输入',False)]:
                if card.get('design',{}).get(flag,default)!=default:
                    common+=' '+flag+' = '+('否' if default else '是')
            # A label or texture override needs a distinct localization alias, never a new library number.
            identity=(uid,card['model_uid'],name,card['en'],icon,entity)
            if card.get('name_key'):identity+=(card['name_key'],)
            mid=card_id(json.dumps(identity,ensure_ascii=False))
            definitions[mid]=(f'型号 = {{ ID = {mid} 来源国 = {key(origin)} 实体 = {entity} 图标 = {icon} '
                              f'{title} }}')
            rows.append(f'跨国 = {{ 型号 = {mid} {common} }}')
        else:
            mid=None
            rows.append('原生池 = { '+common+' '+native_assets(effective,mode,entity,icon)+' }')
            # An inherited model still activates filtering if its icon is unavailable.
            # Keep the real native ID. Never fabricate a texture or a linked card.
            if enhanced and options and card.get('inherited_from') and mode!='icons':
                for actual in words(effective.get('native_models','')) or [entity]:
                    if len(actual)>512 or len(eq)>180:raise ValueError('继承过滤标识符过长')
                    for recipient in recipients(rule):
                        inherited_only.add((recipient,eq,actual))
        audit.append(dict(card,origin=origin,number=numbers.get(uid),rule=rule,export_mode=mode,icon_issue=reason,fallback_reason=reason or paired or '',alias=mid,weight=weight))

        saved=blueprint_tags(card,rule)
        if saved:audit[-1]['blueprint_tags']=saved
        if preview_only or review is not None:reviewed.append((audit[-1],direct.get(id(rule),'')))

    for tag,by_uid in sorted(selected.items()):
        missing=[dict(model_uid=uid,game_tag=tag,enabled=True) for uid in by_uid if tag not in active[uid]]
        view={**state,'models':models,'deployments':state['deployments']+missing}
        missing_mapping={}
        eligible={uid for uid,rules in by_uid.items() if any(id(r) in direct and r.get('mode','managed')!='icons' for r in rules)} if all_active else set()
        for card in export(view,tag,None,cross_rows=set(by_uid),unmapped=missing_mapping if all_active else None,inherit=eligible):
            for rule in by_uid[card['uid']]:
                if card.get('inherited_from') and id(rule) not in direct:continue
                pending.append((card,rule))
        for uid in sorted(missing_mapping):
            m=library[uid]
            entity=m.get('source_entity') or (m.get('source_recipe') or {}).get('entity') or ''
            for rule in by_uid[uid]:
                skipped.append([origins[m['family_uid']],m.get('name_zh') or m.get('name_en') or entity,
                                uid,entity,' '.join(sorted(missing_mapping[uid])),conditions(rule),'','目标项目无装备映射或档位待确认',mapping_note(state['project'],missing_mapping[uid])])
                if preview_only or review is not None:omitted.append((skipped[-1],missing_mapping[uid],direct.get(id(rule),'')))
    for uid,tag,rule in extras:
        m=library[uid]
        icons=[i for i in state['icons'] if i.get('model_uid')==uid and i.get('enabled',True)
               and not i.get('deleted') and i.get('add_to_pool',True) and i.get('relative_path')]
        for eq in words(rule['equipment']):
            ui=config(state,tag,eq)
            custom=card_settings(m,ui,uid,active[uid].get(tag))
            source_uid=custom.get('model') or uid
            source=library.get(source_uid)
            if not source:raise ValueError(eq+' 的指定源型号已失效')
            entity=source.get('source_entity') or (source.get('source_recipe') or {}).get('entity')
            name=custom.get('zh') or rule.get('original_zh') or rule.get('original_en') or m.get('name_zh') or m.get('name_en') or entity
            candidates=[i for i in icons if i.get('equipment')==eq] or icons
            manual=[i for i in candidates if i.get('auto_binding') is False and i.get('add_to_pool',True)]
            preferred=[i for i in manual if i.get('prefer_pool_icon')]
            if len(preferred)==1:candidates=preferred
            elif len(manual)==1:candidates=manual
            icon=rule.get('icon','').strip()
            picked=None if icon else (candidates[0] if len(candidates)==1 else None)
            if not icon and custom.get('icon'):
                picked=next((i for i in state['icons'] if i['icon_uid']==custom['icon']
                           and not i.get('deleted') and i.get('enabled',True)),None)
                icon=picked['relative_path'] if picked else '原版'
            icon=icon or (candidates[0]['relative_path'] if len(candidates)==1 else '原版')
            pending.append((dict(uid=uid,model_uid=source_uid,equipment=eq,entity=entity,icon_resource_uid=(picked or {}).get('resource_uid'),icon=icon.replace('\\','/'),
                     design=ui.get('设计器',{}),separate_icon=False,render_icon=not custom.get('icon') and (picked or {}).get('auto_binding') is not False,
                     name_key=custom.get('key'),
                     name=name,en=custom.get('en') or rule.get('original_en') or m.get('name_en') or name,
                     year=int(m.get('first_service_year') or 1900)),rule))

    # Collect all missing icons before writing any rows. The runtime filters
    # native models if their recipient also has managed cards for that tier.
    from cross_language import roots
    groups=parse_header(state['project'])
    affected=defaultdict(set)
    prepared=[]
    seen_icons={}
    duplicates=defaultdict(set)
    # A saved, unconditional assignment takes precedence over an implicit
    # home-country deployment for exactly the same model and equipment.
    def recipients(rule):
        if rule.get('scope','countries')!='countries':return {'*'}
        target={k:words(rule.get(k,'')) for k in ('countries','groups','exclude')}
        return set(roots(target,groups))
    def blueprint_tags(card,rule):
        if rule.get('mode','managed') in ('icons','models'):return []
        tags=recipients(rule)
        if '*' in tags:tags=set(active[card['uid']])
        return sorted(tag for tag in tags if config(state,tag,card['equipment']).get('blueprintPicture')
                      in ('high-model','model-contour'))
    explicit=set()
    for card,rule in pending:
        if (id(rule) not in implicit and rule.get('mode','managed')=='managed'
                and not any(rule.get(k,'').strip() for k in ('limit','ideologies','cultures','sub_units'))):
            explicit.update((card['uid'],card['equipment'],tag) for tag in recipients(rule))
    pending=[(card,rule) for card,rule in pending if id(rule) not in implicit or
             (card['uid'],card['equipment'],rule['countries']) not in explicit]
    def ranked(rows):
        return list(assign_recipients(rows,library,recipients,lambda tag,eq:config(state,tag,eq).get('默认')))
    pending=ranked(pending)
    if all_active and (state['project'].get('tier_inheritance') or state['project'].get('tier_preferences')):
        from explicit_inheritance import fill_equipment
        public=[]
        if state['project'].get('cross_native','').strip():
            with tempfile.TemporaryDirectory() as tmp:
                entry=Path(tmp)/'public.txt'
                entry.write_text(shared_header(state['project'])+'\n原生池={作用域=default 装备=check 模型=check_entity}','utf8')
                public=appearance.compile_input(entry,allow_cross=True)['原生池'][:-1]
        from hio4_countries import home_tags
        pending=ranked(fill_equipment(state['project'],pending,library,recipients,public,homes=home_tags(state)))
    from rendered_icons import resolve_icons
    jobs,pending,images=resolve_icons(pending,icon_plan)
    if icon_plan=='artwork':
        from designer_blueprints import artwork_plan
        return artwork_plan(state['project'],jobs,
                            (dict(card,blueprint_tags=blueprint_tags(card,rule)) for card,rule in pending))
    if icon_plan:return jobs
    preview_issues=[] if effects and preview_only else None
    warnings_local,overridden=export_checks(state,[dict(card,export_mode=rule.get('mode','managed'))
        for card,rule in pending],preview_issues=preview_issues) if all_active else ([],{})
    for card,rule in pending:
        mode=rule.get('mode','managed')
        reason=''
        if mode=='managed' or (mode=='native' and not words(rule.get('native_icons',''))):
            reason=icon_issue(card['icon'],mode=='managed',card.get('icon_resource_uid'))
            if not reason:
                reason=overridden.get((card.get('model_uid') or card['uid'],card.get('icon_resource_uid'),card['icon']),'')
        tags=recipients(rule)
        eq=card['equipment']
        if reason:affected[eq].update(tags)
        if all_active and mode=='managed' and not reason:
            for tag in tags:
                ident=(tag,eq,card['icon'].lower())
                if seen_icons.setdefault(ident,card['uid'])!=card['uid']:
                    duplicates[eq].add(tag)
                    affected[eq].add(tag)
        prepared.append((card,rule,reason,tags))
    if rebuild and not effects and (standalone or preview_only):
        inputs=ModelInputs(state,library)
        inputs.prepare(prepared,reference=not standalone)
        if preview_only:inputs=None
    # A broad managed scope intersects every missing-icon recipient of its tier.
    for card,rule,reason,tags in prepared:
        eq=card['equipment']
        if affected[eq] and '*' in tags and rule.get('mode','managed')=='managed':
            affected[eq].add('*')
    for card,rule,reason,tags in prepared:
        fallback=affected[card['equipment']]
        if not reason and rule.get('mode','managed')=='managed' and fallback:
            paired=tags if '*' in fallback else tags & fallback
            if paired:
                def subset(part):
                    if part==tags:return rule
                    return {**rule,'groups':'','exclude':'','countries':' '.join(sorted(part))}
                cause='同范围多个型号共用图标' if duplicates[card['equipment']] & paired else '同一接收范围有缺图型号'
                render_card(card,subset(paired),'',cause)
                if tags-paired:render_card(card,subset(tags-paired),'',False)
                continue
        render_card(card,rule,reason,False)

    header=shared_header(state['project'])
    if effects and preview_only and not rows and not re.search(r'原生池\s*=',header):
        from export_effects import summarize
        return summarize(state,{'原生池':[],'跨国':{'deployments':[]}},[],options,recipients,len(skipped))
    if preview_only and not rows and skipped and not re.search(r'原生池\s*=',header):
        return dict(cross=True,preview=True,models=0,managed=0,native=0,unmapped_count=len(skipped),
                    model_only_fallbacks=0,native_fallbacks=0,revision=state['project']['revision'],
                    warnings=['全部分配待确认，当前无法生成补丁。'],dependencies=[],
                    entries=review_plan(state,reviewed,omitted,active,{'原生池':[]},numbers))
    if not rows and not header and skipped:raise ValueError('没有可导出的装备映射，请检查项目依赖与型号定位')
    if not rows and not header:raise ValueError('请先启用跨国分配，或添加原生池')
    source='\n'.join([header,*definitions.values(),*rows])+'\n'
    with tempfile.TemporaryDirectory(prefix='pro_check_') as temp:
        entry=Path(temp)/'equipment.txt'
        if header:
            entry.write_text(header,'utf8')
            if any(not re.fullmatch(r'(国家组|原生池)\d+',k) for k in appearance.parse(entry)):
                raise ValueError('公共规则只能填写国家组与原生池')
        entry.write_text(source,'utf8')
        plan=appearance.compile_input(entry,allow_cross=True)
    if effects and preview_only:
        from export_effects import summarize
        return dict(summarize(state,plan,audit,options,recipients,len(skipped)),issues=preview_issues)
    from physical_scene import deliver
    scene_ids={r.get('model_uid') or r['uid'] for r in audit if r.get('export_mode')!='icons'}
    if preview_only:deliver(state,scene_ids)
    dependencies,warnings=patch_dependencies(state['project'],library,audit)
    if not standalone:
        # Bound icons can live in a different workshop than the mesh.
        from hio4_source_relinks import host_mod_name
        from independent_assets import folder,retained
        base=retained(state['project'])
        used_icons={r.get('icon_resource_uid') for r in audit if r['export_mode']!='models'}-{None}
        sources={r['source_uid'] for r in state['resources'] if r['resource_uid'] in used_icons}
        for s in state['sources']:
            if s['source_uid'] not in sources or not s.get('root_path'):continue
            path=folder(s['root_path'])
            if any(path.is_relative_to(p) for p in base):continue
            if (name:=host_mod_name(path)) and name not in dependencies:dependencies.append(name)
    if standalone:
        if re.search(r'原生池\s*=',header):raise ValueError('独立模式无法追踪手写公共原生池，请改用型号分配')
        if skipped:raise ValueError('有未映射的启用型号，请先检查项目分配，调整定位或停用后重试')
        dependencies,warnings=patch_dependencies(state['project'],{},[])
    warnings.extend(warnings_local)
    required=sorted({name for r in audit for name in r.get('project_unlock',{}).get('dlc',[])})
    if required:warnings.append('特殊项目的装备解锁需要 DLC '+ '、'.join(required)+'。未检查启动器启用状态。')
    missing_count=sum(bool(r['icon_issue']) for r in audit)
    if issues:
        warnings.append(f'{missing_count} 条分配缺图，仅导出模型。另有 {len(issues)-missing_count} 条分配因同范围缺图或共用图标改为原生模型和图标，不联动名称。详见 issues.csv')
    if skipped:
        warnings.append(f'{len(skipped)} 条分配未能确定目标装备，已保留在项目中，未写入补丁。请查看 issues.csv 的处理列')
        issues.extend(skipped)
    if not preview_only:
        title=state['project'].get('mod_name') or state['project']['name']
        if any(any(c in s for c in ('\n','\r','"')) for s in [title,*dependencies]):
            raise ValueError('补丁名称和依赖名称不能包含换行或双引号')
    summary=dict(cross=True,standalone=standalone,inherited=sum(bool(r.get('inherited_from')) for r in audit),unmapped_count=len(skipped),model_only_fallbacks=missing_count,
                 native_fallbacks=len(issues)-len(skipped)-missing_count,dependencies=dependencies,
                 warnings=warnings,models=len({r['uid'] for r in audit}),
                 managed=len(plan['跨国']['deployments']) if enhanced else 0,native=len(plan['原生池']),
                 revision=state['project']['revision'])
    summary['inherited_only']=len(inherited_only)
    sprites={}
    if all_active and rebuild:
        from manual_icons import defaults
        sprites=defaults(state,audit,recipients,enhanced)
        if sprites:summary['manual_sprites']=sorted(sprites)
    sources=None
    if (summary['managed'] or inherited_only) and (options or {'hide_host','hide_official'} & state['project'].get('plugin_controls',{}).keys()):
        from plugin_controls import source_table
        sources,notes=source_table(state['project'])
        warnings.extend(notes)
    if rebuild:
        from owned_assets import namespace
        summary['asset_prefix']=namespace(state['project'])
    if review is not None:
        # F4 must preview the final promoted cards, including models without an icon.
        review.update(tags=[tag for _,tag in reviewed],omitted=omitted,active=active,numbers=numbers)
    if preview_only:
        summary['warnings']=[w.split('详见 issues.csv')[0].split('请查看 issues.csv')[0] for w in warnings]
        entries=review_plan(state,reviewed,omitted,active,plan,numbers)
        if not enhanced:
            for item in entries:
                if item['mode']=='managed':item.update(mode='native',requested='native',design={},name_key=None)
        return dict(summary,preview=True,entries=entries)
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    target=root/(('Independent_027_' if standalone else 'Cross_027_')+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    # Publish the complete, relocatable tree atomically.
    with tempfile.TemporaryDirectory(dir=root,prefix='.pro-stage-') as temp:
        final=Path(temp)/'patch'
        f3=bool(summary['managed'] and options and not _intermediate)
        from semantic_assets import card_stems
        public=rebuild and not _intermediate
        patch=workshop_files(plan,final,state['project'],dependencies,enhanced,
                             bindings=audit if f3 else None,sources=sources,
                             stems=card_stems(state,audit) if public else None,
                             prefix=summary.get('asset_prefix') if public else None)
        deliver(state,scene_ids,patch,prefixes=inputs.scene_prefixes if inputs else None)
        trace = {'compiler_entities':compiler_entities} if compiler_entities else {}
        if sprites:trace['manual_sprites']=sprites
        if rebuild:
            summary['assets']=stage(state,library,audit,patch,trace=trace,reference=not standalone,images=images,inputs=inputs)
            inputs=None  # release donor indexes before reopening the staged mod
            if trace.get('source_variants'):
                warnings.append('已按来源国或来源文件分开同名模型或同路径资源，详见 resource_map.json 的 source_variants')
            if not standalone:
                # A sound, attachment or animation can come from a third Mod.
                # Register only actual providers beyond the selected game and host.
                base=retained(state['project'])
                added=[]
                for provider in map(Path,trace['providers']):
                    if provider in base:
                        continue
                    label=host_mod_name(provider)
                    if not label:
                        raise ValueError('物理依赖缺少可识别的 Mod 描述文件 '+provider.name)
                    if label not in dependencies:
                        added.append(label)
                        dependencies.append(label)
                if added:
                    descriptor=patch/'descriptor.mod'
                    text=descriptor.read_text('utf8')
                    text=re.sub(r'(?m)^dependencies=\{ .* \}$','',text)
                    descriptor.write_text(text.rstrip()+'\ndependencies={ '+' '.join(map(quoted,dependencies))+' }\n','utf8')
                    meta=patch/'hio4/manifest.json'
                    if meta.is_file():
                        data=json.loads(meta.read_text('utf8'))
                        data['dependencies']=dependencies
                        meta.write_text(json.dumps(data,ensure_ascii=False,indent=2),'utf8')
            if _intermediate:
                summary['_trace']=trace
        elif images:
            from rendered_icons import write_image
            for row in audit:
                if row['icon'] in images and row['export_mode']!='models':
                    write_image(patch,row['icon'],images[row['icon']])
        if summary['managed']:
            from plugin_controls import compile_controls
            controls=compile_controls(state['project'])
            policy=(patch/'hio4/model_filter.ini').read_text('utf8').strip()
            expected=controls['filter026']
            if f3 and sources and sources.splitlines()[0]=='0\t0':
                expected=expected.replace('mode=imported','mode=off')
            if policy!=expected:
                raise ValueError('026 过滤策略与读取器不匹配')
            if state['project'].get('plugin_controls'):
                (patch/'hio4/buttons.ini').write_text(controls['buttons']+'\n','utf8')
        if inherited_only:
            meta=patch/'hio4'
            meta.mkdir(exist_ok=True)
            if not summary['managed']:
                manifest=dict(type='HIO4ModelPlugin',schema_version=1,minimum_plugin_version='0.9.27',
                              requires_plugin=False,native_fallback=True,id=patch.name,name=title,
                              dependencies=dependencies,models={},filter_only=True)
                (meta/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
            text=''.join('\t'.join(row)+'\n' for row in sorted(inherited_only))
            if len(text.encode())>4194304:raise ValueError('继承过滤表超过读取器限制')
            (meta/'inherited.tsv').write_text(text,'utf8',newline='\n')
        if sources and not f3:
            from plugin_controls import write_sources
            write_sources(patch,sources)
        if all_active:
            (final/'requirements.json').write_text(json.dumps(dict(package_mode='standalone' if standalone else 'patch',dependencies=dependencies,
                requires_plugin=False,plugin=bool(summary['managed'] or inherited_only),warnings=warnings),ensure_ascii=False,indent=2),'utf8')
        if issues:
            with (final/'issues.csv').open('w',encoding='utf-8-sig',newline='') as stream:
                writer=csv.writer(stream)
                writer.writerow(['来源国','名称','型号 UID','实体','装备','分配条件','原图标','原因','处理'])
                for row in issues:
                    writer.writerow(["'"+v if v.lstrip().startswith(('=','+','-','@')) else v for v in row])
        (final/'equipment.txt').write_text(source,'utf8')
        (final/'bindings.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),'utf8')
        from mod_export import delivery
        if rebuild and not _intermediate:
            from owned_assets import isolate
            summary['assets'].update(isolate(final,patch,state,audit,plan,trace=trace))
            warnings.extend(summary['assets']['name_audit']['warnings'])
            if n:=summary['assets']['name_audit']['material_review']:
                warnings.append(f'{n} 处依赖网格的内嵌材质不在同目录，需实机复核。详见 resource_map.json 的 material_review。')
            (final/'bindings.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),'utf8')
            (final/'appearance.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2),'utf8')
        if not _intermediate:
            from designer_blueprints import export_blueprints
            export_blueprints(final,patch,state['project'],audit,summary)
        delivery(final,patch,options)
        finish_export(final,target)
    return dict(summary,path=str(target))
