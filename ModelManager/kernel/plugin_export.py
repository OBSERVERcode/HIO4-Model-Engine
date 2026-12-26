"""Project snapshot -> plugin input v1. No publishing or game modifications."""
from pathlib import Path
from collections import defaultdict
from auto_weights import family_weights
from datetime import datetime
import json,sys,re,hashlib,tempfile
from hio4_core import validate
from hio4_tier_plan import project_plan,entries as tier_entries
from interface_config import config,stage_lines,card_id,export_config
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
import appearance

def finish_export(stage,dest):
    """Windows may briefly hold new metadata open. Never merge with an existing output."""
    import time
    for delay in (0.05,0.1,0.2,0.4,0.8,1.6,None):
        if dest.exists():raise FileExistsError(dest)
        try:
            stage.rename(dest)
            return
        except PermissionError as exc:
            if delay is None or getattr(exc,'winerror',None) not in (5,32):raise
            time.sleep(delay)


def quoted(text):
    if '"' in text or '\n' in text or '\r' in text:
        raise ValueError('名称含有 v1 不支持的双引号或换行：'+repr(text))
    return json.dumps(text,ensure_ascii=False)

def canonical(c):
    if c.get('unified') or not any(c.get('model_'+k) for k in ('zh','en','key')):return c
    return {**c,**{k:c.get('model_'+k) or (c.get(k) if k!='key' else '') for k in ('zh','en','key')}}

def card_settings(model,ui,uid,binding=None):
    custom=dict(canonical(model.get('game_card') or {}))
    for local in ((binding or {}).get('game_card') or {},ui.get('cards',{}).get(uid,{}) or {}):
        local=canonical(local)
        for prefix in ('','model_','icon_'):
            if local.get(prefix+'zh') or local.get(prefix+'en'):
                custom.pop(prefix+'key',None)
        custom.update({k:v for k,v in local.items() if v not in ('',None)})
    custom.pop("weight",None)
    custom.pop("iconWeight",None)
    return custom

def card_text(card,prefix,zh,en):
    if card.get(prefix+'key'):
        key=card[prefix+'key']
        if not re.fullmatch('[a-zA-Z0-9_]+',key):raise ValueError('无效的名称键')
        return '{ 键 = '+key+' }'
    return '{ 简中 = '+quoted(card.get(prefix+'zh') or zh)+' 英文 = '+quoted(card.get(prefix+'en') or en)+' }'

def export(state,country,root,roster=None,*,cross_rows=None,unmapped=None,inherit=None,icon_plan=False):
    from rendered_icons import IconBatch,write_image
    batch=IconBatch(icon_plan)
    if not re.fullmatch('[A-Z0-9]{3}',country):raise ValueError('国家代码无效')
    errors=validate(state) if cross_rows is None else []
    if errors:raise ValueError('项目校验失败：'+' / '.join(errors[:5]))
    models={m['model_uid']:m for m in state['models'] if m.get('enabled') and not m.get('deleted')}
    expected={d['model_uid'] for d in state['deployments'] if d.get('enabled',True) and not d.get('deleted') and d['model_uid'] in models and d['game_tag']==country}
    if cross_rows is not None:
        expected &= cross_rows
    if not expected:raise ValueError('没有已启用的部署')
    selection={**state,'deployments':[d for d in state['deployments'] if d['game_tag']==country]}
    bindings={d['model_uid']:d for d in selection['deployments'] if not d.get('deleted') and d.get('enabled',True)}
    sources={c['country_uid']:c['source_tag'] for c in state['countries']}
    families={f['family_uid']:sources.get(f['country_uid']) for f in state['families']}
    origin={u:families.get(m.get('family_uid')) for u,m in models.items()}
    from special_export import include_grants
    plan=include_grants(selection,project_plan(selection,strict=cross_rows is None))
    # UTT inherits this unnumbered project unlock outside the standard tier tree.
    routes={r['route_uid']:r.get('archetype') for r in state['routes']}
    if (state['project'].get('model_import') or {}).get('host_kind') in ('utt','vanilla','kr','rt56','tech60'):
        for uid in expected:
            m=models[uid]
            if any(routes.get(r)=='armored_support_vehicle' for r in [m.get('route_uid'),*m.get('route_uids',[])]):
                plan.setdefault((uid,country,'armored_support_vehicle'),dict(equipment='armored_support_vehicle_1',technology='sp_land_military_engineering_vehicles',year=1939))
    icons=defaultdict(list)
    for icon in state['icons']:
        if icon.get('deleted') or not icon.get('enabled',True) or not icon.get('add_to_pool',True):continue
        if icon.get('game_tag') not in (country,'',None,origin.get(icon.get('model_uid'))):continue
        if icon.get('relative_path'):icons[icon.get('model_uid')].append(icon)
    groups=defaultdict(dict)
    for (uid,tag,role),slot in tier_entries(plan):
        if uid not in expected or tag!=country:continue
        eq=slot.get('equipment')
        if not eq and unmapped is not None:
            unmapped.setdefault(uid,{})[role]=slot
            continue
        if not eq:raise ValueError(f'{role} 的科技档位需要确认')
        groups[eq][uid]=(role,slot)
    missing=expected-{uid for group in groups.values() for uid in group}
    if unmapped is not None:
        for uid in missing:
            m=models[uid]
            unresolved=unmapped.setdefault(uid,{})
            for rid in (m.get('route_uid'),*m.get('route_uids',[])):
                if role:=routes.get(rid):unresolved.setdefault(role,{})
    elif missing:raise ValueError('缺少装备映射：'+'、'.join(str(models[m].get('name_zh') or m) for m in sorted(missing)[:8]))
    if inherit:
        from tier_inheritance import expand
        from hio4_countries import home_tags
        expand(state['project'],country,models,groups,inherit,homes=home_tags(state))
    lines=['国家 = '+country,'命名空间 = H4MM']
    report=[]
    from interface_config import role_data
    from short_names import short_overrides,write_short_names
    stage_host,tiers,_native=role_data(state)
    full=short_overrides(state['project'],country,'full')
    def type_names(equipment,ui):
        shared=state['project'].get('interface_configs',{}).get(f'{stage_host}/*/@type/{equipment}',{})
        subtitle=shared.get('生产',{}).get('副标题') or (ui.get('生产') or {}).get('副标题')
        automatic=tiers.get(equipment,{}).get('defaults',{}) if not subtitle else {}
        labels={**automatic,**full.get(equipment,{})}
        if subtitle and subtitle.get('mode')=='text':
            labels.update({k:subtitle[k] for k in ('zh','en') if subtitle.get(k,'').strip()})
        if labels:
            full[equipment]=labels
        return labels
    if roster and set(groups)<=roster.keys():
        from utt_stages import inherited_source
        for eq in roster.keys()-groups.keys():
            if inherited_source(eq,groups,roster):
                type_names(eq,config(state,country,eq))
    for equipment,group in sorted(groups.items()):
        years={u:int(models[u].get('first_service_year') or slot['year']) for u,(_,slot) in group.items()}
        inherited={u for u,(_,slot) in group.items() if slot.get('inherited_from')}
        ui=config(state,country,equipment)
        pinned=ui.get('默认')
        if pinned and pinned not in group and cross_rows is None:
            raise ValueError(equipment+' 的默认型号不在当前档位，请重设')
        weights=family_weights(models,years,pinned,inherited,country+'/'+equipment)
        main=next(iter(weights))
        role0,tier=group[main]
        ui=export_config(state['project'],country,equipment,role0,tier['technology'] or equipment,ui,tiers.get(equipment,{}).get('research_defaults'),
                         tiers.get(equipment,{}).get('production_defaults'))
        labels=type_names(equipment,ui)
        if labels and not ui['生产'].get('副标题'):
            ui['生产']['副标题']={'mode':'text',**labels}
        key=card_id
        lines.extend(['',equipment+' = {','    默认 = '+key(main),'    屏蔽 = 导入时',*stage_lines(ui,group,quoted,state['icons']),'    模型 = {'])
        for uid,w in weights.items():
            m=models[uid]
            role,slot=group[uid]
            custom=card_settings(m,ui,uid,bindings.get(uid))
            source_uid=custom.get('model') or uid
            if source_uid not in group:raise ValueError(equipment+' 的 3D 模型已不在当前定位，请重设绑定')
            source_model=models[source_uid]
            ent=source_model.get('source_entity') or (source_model.get('source_recipe') or {}).get('entity')
            if not ent:raise ValueError('缺少源实体：'+str(m.get('name_zh') or uid))
            zh=(m.get('linked_names') or {}).get(role) or m.get('name_zh') or m.get('name_en') or ent
            en=m.get('name_en') or zh
            available=[i for i in icons[uid] if not i.get('registration_only') or
                       (i.get('game_tag')==country and i.get('equipment')==equipment)]
            candidates=[i for i in available if i.get('game_tag') in (country,'',None)]
            candidates=candidates or available
            matches=[i for i in candidates if not i.get('equipment') or i.get('equipment')==equipment or i.get('archetype')==role]
            if not matches and candidates:
                # Repeated registrations for a single model can all reference one DDS.
                # Never collapse different resources, host layers or output paths.
                pictures={(i.get('source_uid'),i.get('resource_uid'),i['relative_path'].replace(chr(92),'/'))
                          for i in candidates}
                if len(candidates)==1 or (len(pictures)==1 and candidates[0].get('resource_uid') and candidates[0].get('source_uid')):
                    matches=candidates[:1]
            matches.sort(key=lambda i:(i.get('auto_binding') is not False,not i.get('prefer_pool_icon'),i.get('equipment')!=equipment,i.get('game_tag')!=country,not i.get('default_for_chassis'),i['icon_uid']))
            icon=matches[0]['relative_path'].replace('\\','/') if matches else '原版'
            opts=state['project'].get('model_import') or {}
            if cross_rows is not None and opts.get('format_cards'):
                from hio4_symbols import localized_name
                values=dict(m,name_zh=zh,name_en=en)
                source_year=slot.get('source_year') or slot.get('year') or m.get('first_service_year')
                zh=localized_name(values,country,year=source_year,options=opts)
                en=localized_name(values,country,'en',year=source_year,options=opts)
            if custom.get('zh'):zh=custom['zh']
            if custom.get('en'):en=custom['en']
            override=custom.get('icon')
            if override:
                if override=='原版':icon='原版'
                else:
                    source=next((i for i in state['icons'] if i['icon_uid']==override and not i.get('deleted') and i.get('enabled',True)),None)
                    if not source and cross_rows is None:raise ValueError(equipment+' 的指定图标已失效')
                    icon=((source or {}).get('relative_path') or '原版').replace(chr(92),'/')
            # An imported DDS is already final artwork, even when the model
            # has a cached side view or the user asks to rebuild automatic icons.
            automatic=not override and not (matches and matches[0].get('auto_binding') is False)
            if cross_rows is None and automatic:
                icon=batch.select(uid,source_uid,icon)
            year=int(m.get('first_service_year') or slot['year'])
            iw=w
            titles=' 名称 = '+card_text(custom,'',zh,en)
            # B cards without split labels use the one shared model title.
            lines.append('        '+key(uid)+' = { 实体 = '+ent+' 图标 = '+quoted(icon)+titles+' 权重 = '+w+' 图标权重 = '+iw+' }')
            report.append(dict(uid=uid,id=key(uid),equipment=equipment,role=role,technology=slot['technology'],year=year,weight=w,iconWeight=iw,model_uid=source_uid,default=uid==main,entity=ent,icon=icon,iconChoices=len(matches),name=zh))
            if slot.get('inherited_from'):
                report[-1].update(inherited_from=slot['inherited_from'],inherit_kind=slot['inherit_kind'])
            if slot.get('project_unlock'):report[-1]['project_unlock']=slot['project_unlock']
            if cross_rows is not None:
                if automatic:report[-1]['render_icon']=True
                selected_icon=source if override and override!='原版' else (matches[0] if matches and not override else None)
                report[-1].update(icon_resource_uid=(selected_icon or {}).get('resource_uid'),en=en,name_key=custom.get('key'),design=ui.get('设计器',{}),
                                  separate_icon=False)
        lines.extend(['    }','}'])
    if cross_rows is not None:
        return report
    if icon_plan=='artwork':
        from designer_blueprints import artwork_plan
        return artwork_plan(state['project'],list(batch.jobs),report,country)
    if icon_plan:return list(batch.jobs)
    root.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage=Path(tmp)/'export'
        stage.mkdir()
        entry=stage/'equipment.txt'
        entry.write_text('\n'.join(lines)+'\n','utf8')
        compiled=appearance.compile_input(entry)
        appearance.export(compiled,stage/'compiled')
        from designer_blueprints import export_blueprints
        blueprint_info={}
        export_blueprints(stage,stage/'compiled',state['project'],report,blueprint_info,country)
        for rel,content in batch.images.items():write_image(stage/'compiled',rel,content)
        from physical_scene import deliver
        deliver(state,{r['model_uid'] for r in report},stage/'compiled')
        from utt_stages import native_production_title, protect_base_keys
        bases={eq for eq,tier in tiers.items() if tier.get('base')==eq and
               native_production_title(tier['role'],eq)}
        full=protect_base_keys(full,bases)
        if full:
            write_short_names(stage/'compiled',full,'full')
            (stage/'full_names.json').write_text(json.dumps(full,ensure_ascii=False,indent=2),'utf8')
        shorts=short_overrides(state['project'],country)
        if shorts:
            write_short_names(stage/'compiled',shorts)
            (stage/'short_names.json').write_text(json.dumps(shorts,ensure_ascii=False,indent=2),'utf8')
        assert sum(len(g['模型']) for g in compiled['装备组'])==len(report)
        (stage/'bindings.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
        final=root/(country+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
        finish_export(stage,final)
    return dict(path=str(final),country=country,models=len(expected),groups=len(groups),cards=len(report),fallback=sum(r['icon']=='原版' for r in report),multiple=sum(r['iconChoices']>1 for r in report),revision=state['project']['revision'],**blueprint_info)


def export_utt(state,country,folder,*,workshop=False,options=None):
    """Use this tab's saved snapshot. The standalone exporter must never reopen another project."""
    import subprocess
    from native_fields import roots
    from hio4_tier_plan import host
    if country!='USA' or host(state['project'])!='utt':
        raise ValueError('UTT 补丁目前仅支持美国 UTT 项目')
    paths=dict(roots(state['project']))
    if not {'UTT','原版'}<=paths.keys():raise ValueError('请先连接游戏和 UTT 目录')
    engine=Path(__file__).resolve().parents[2]
    metadata=engine/'tests/UTT_USA_AB/USA_AB'
    if not (metadata/'美国全装备核对.csv').is_file():raise ValueError('缺少 UTT 美国装备清单')
    import csv
    with (metadata/'美国全装备核对.csv').open(encoding='utf-8-sig') as f:
        result=export(state,country,folder,{r['装备ID']:r for r in csv.DictReader(f)})
    entry=Path(result['path']).resolve()
    output=entry/('UTT_USA_027' if workshop else 'UTT_USA')
    from local_mod import identity
    wid=identity(state['project'])
    from plugin_controls import compile_controls
    controls=compile_controls(state['project'])
    with tempfile.TemporaryDirectory(dir=entry,prefix='.utt-stage-') as tmp:
        stage=Path(tmp)/'UTT_USA'
        flags=[]
        if workshop:
            from semantic_assets import card_stems
            from owned_assets import namespace
            bindings=json.loads((entry/'bindings.json').read_text('utf8'))
            names=Path(tmp)/'names.json'
            names.write_text(json.dumps(card_stems(state,bindings)),'utf8')
            flags=['--workshop-id',wid,'--prefix',namespace(state['project']),'--names',str(names)]
        proc=subprocess.run([sys.executable,'-B','-X','utf8',str(Path(__file__).resolve().with_name('utt_patch.py')),
                             str(paths['原版']),str(paths['UTT']),str(metadata),'--input',str(entry/'equipment.txt'),'--output',str(stage),*flags],
                             cwd=engine,capture_output=True,encoding='utf8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if proc.returncode:
            msg=(proc.stderr or proc.stdout).strip().splitlines()
            raise ValueError('UTT 补丁生成失败，已保留独立输入 '+str(entry)+' · '+(msg[-1] if msg else '未知错误'))
        report=json.loads((stage/'manifest.json').read_text('utf8'))
        mod=stage/'H4_UTT_USA_B024'
        (mod/'hio4/buttons.ini').write_text(controls['buttons']+'\n','utf8')
        (mod/'hio4/model_filter.ini').write_text(controls['filter026' if workshop else 'filter024']+'\n','utf8')
        descriptor=(mod/'descriptor.mod').read_text('utf8').rstrip()
        if workshop:
            from plugin_controls import source_table,write_sources
            table,result['warnings']=source_table(state['project'])
            write_sources(mod,table)
            mod.with_suffix('.mod').unlink()
            (stage/'mod').mkdir()
            mod=mod.rename(stage/'mod'/wid)
            from mod_export import delivery
            delivery(stage,mod,options)
            # The saved diagnostic travels with the export. Keep absolute paths in the API only.
            portable={**report,'path':'../equipment.txt'}
            (stage/'manifest.json').write_text(json.dumps(portable,ensure_ascii=False,indent=2),'utf8')
            report['dependencies']=json.loads((mod/'hoi4/manifest.json').read_text('utf8'))['dependencies']
        else:mod.with_suffix('.mod').write_text(descriptor+'\npath='+quoted((output/mod.name).as_posix())+'\n','utf8')
        if result.get('blueprints'):
            from designer_blueprints import export_blueprints
            export_blueprints(stage,mod,state['project'],json.loads((entry/'bindings.json').read_text('utf8')),result,country)
        finish_export(stage,output)
    result['patch']={**report,'directory':str(output)}
    return result
