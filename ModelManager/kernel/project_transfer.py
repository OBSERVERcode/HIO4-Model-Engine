"""Add a batch or a single row to another managed project without touching its draft."""
import copy
from pathlib import Path
from hio4_core import load,open_db,new_uid
from hio4_preparation import dispatch_preparation,read,inherit_positions
from hio4_host_profiles import effective_routes,carry_roles,host
from unified_scan import materialize


def transfer(source,q):
    origin=load(source)
    if origin['project']['revision']!=q['revision']:
        raise ValueError('来源已修改，请刷新')
    target=Path(q['target'])
    if not target.is_file():raise ValueError('目标项目不存在')
    dest=open_db(target)
    try:
        main=load(dest)
        if main['project'].get('project_kind')=='batch':raise ValueError('请选择模型管理项目')
        if main['project']['revision']!=q['target_revision'] or main['project']['project_uid']!=q['target_uid']:
            raise ValueError('目标项目已变化，请重新选择')
        if q.get('linkedBatch'):
            inherit_positions(origin,main)
        draft=read(source,origin)
        if draft['revision']!=q['preparation_revision']:raise ValueError('来源已修改，请刷新')
        return append(dest,main,draft,q,target)
    finally:
        dest.close()


def append(dest,main,draft,q,target):
    keep=q.get('keep_position',True)
    data=copy.deepcopy(draft['state'])
    requested={m['model_uid']:m for m in q['state']['models'] if m.get('import_selected') and not m.get('deleted')}
    models=[m for m in data['models'] if m['model_uid'] in requested and not m.get('deleted')]
    if not models or len(models)!=len(requested):raise ValueError('选中的型号已变化，请重新扫描')
    countries={c['country_uid']:c['source_tag'] for c in data['countries']}
    from source_classification import register_tags
    destination=dict(countries=copy.deepcopy(main['countries']))
    targets={c['source_tag']:c['country_uid'] for c in destination['countries']}
    src_routes={r['route_uid']:r['archetype'] for r in data['routes']}
    routes={r['archetype']:r for r in effective_routes(main)}
    existing={m.get('source_entity') for m in main['models'] if not m.get('deleted')}
    remap={}
    for m in models:
        row=requested[m['model_uid']]
        from scan_relations import check_choice
        check_choice(dict(row,source_inventory=m['source_inventory']),draft)
        m['original_choices']=copy.deepcopy(row.get('original_choices',{}))
        if 'manual_icon' in row:m['manual_icon']=row['manual_icon']
        else:m.pop('manual_icon',None)
        if m.get('source_entity') in existing and m['source_inventory'].get('plugin_card'):
            same=any(not old.get('deleted') and old.get('source_recipe')==m.get('source_recipe')
                     and old.get('source_inventory',{}).get('plugin_card')==m['source_inventory']['plugin_card']
                     and not row.get('target_family_uid') and not row.get('original_choices')
                     and all(old.get(k)==row.get(k) for k in ('manual_icon','source_mesh_override',
                             'recipient_tag','name_en','name_zh','author'))
                     and bool(old.get('route_uid'))==bool(keep and row.get('route_uid'))
                     for old in main['models'])
            if same:continue
            raise ValueError('目标项目已有该插件型号 '+m['source_entity'])
        if row.get('target_family_uid') and row['target_family_uid'] not in {
                x['pending_family']['family_uid'] for x in models}:
            raise ValueError('跨项目导入改型需要同时选择本批基础型号')
        for field in ('name_en','name_zh','author','recipient_tag','route_uid','route_uids','reality_role','additional_roles','role_origin',
                      'routes_unlocked','mapping_disabled','variant_suffix','variant_suffix_zh','target_family_uid','family_mode','attach_import_mode',
                      'source_mesh_override','first_service_year','major_class','subrange','is_base'):
            if field in row:m[field]=row[field]
        m['import_selected']=True
        f=m['pending_family']
        for k in ('country_uid','first_service_year','major_class','subrange'):
            if k in row['pending_family']:f[k]=row['pending_family'][k]
        code=countries.get(f['country_uid'])
        if code and code not in targets and (m.get('source_inventory',{}).get('classification') or {}).get('country')==code:
            register_tags(destination,[code])
            targets.update({c['source_tag']:c['country_uid'] for c in destination['countries']})
        if code not in targets:raise ValueError('目标项目缺少国家 '+str(code))
        f['country_uid']=targets[code]
        # A model pin identifies a route in its own project. Translate by
        # equipment only on the same host, never copy a foreign route UID.
        m.pop('model_route_links',None)
        if keep:
            from hio4_preparation import can_bind
            keys=list(dict.fromkeys(x for x in [m.get('route_uid'),*m.get('route_uids',[])] if x))
            target_host=host(main['project'])
            pin=(row.get('model_route_links') or {}).get(target_host,{})
            if target_host==host(data['project']) and 'route_uid' in pin:
                key=src_routes.get(pin['route_uid'])
                mapped=[routes[key]] if key in routes else []
                m['model_route_links']={target_host:{'route_uid':mapped[0]['route_uid'] if mapped else ''}}
            elif m.get('reality_role'):
                mapped=[r for r in effective_routes(main) if m['reality_role'] in r['reality_roles']]
            else:
                mapped=[routes[src_routes[k]] for k in keys if src_routes.get(k) in routes] if can_bind(m) else []
            m.update(route_uid='',route_uids=[])
            if mapped:
                m.update(route_uid=mapped[0]['route_uid'],route_uids=[r['route_uid'] for r in mapped])
                if not m.get('reality_role'):f.update(major_class=mapped[0]['major_class'],subrange=mapped[0]['subrange'])
            card=m['source_inventory'].get('plugin_card')
            if mapped and card and not m.get('reality_role') and card['host']!=main['project'].get('model_import',{}).get('host_kind','vanilla'):
                raise ValueError('目标项目宿主不同，无法保留科技档位。请关闭维持定位或选择相同宿主。')
        for k in (m['model_uid'],m['appearance_uid'],m['source_uid'],f['family_uid']):
            remap.setdefault(k,new_uid())
    models=[m for m in models if m['model_uid'] in remap]
    if not models:return dict(merged=0,icons_bound=0)
    def translate(row):
        if isinstance(row,dict):return {k:translate(v) for k,v in row.items()}
        if isinstance(row,list):return [translate(v) for v in row]
        return remap.get(row,row) if isinstance(row,str) else row
    data['models']=models
    data['sources']=[r for r in data['sources'] if r['source_uid'] in remap]
    data['appearances']=[r for r in data['appearances'] if r['appearance_uid'] in remap]
    carry_roles(data['project'],main['project'],models)
    data=translate(data)
    for k in ('project','countries','routes'):data[k]=copy.deepcopy(main[k])
    data['countries']=destination['countries']
    copied=None
    try:
        if q.get('copy_assets') or any('selected_files' in Path(p).parts for m in data['models']
                for p in [m['source_recipe']['source_path'],*m['source_recipe']['dependency_roots']]):
            copied=materialize(data,target.parent)
        return dispatch_preparation(dest,dict(action='preparation_merge',revision=main['project']['revision'],
            preparation_revision=0,keep_position=keep),incoming=data)
    except Exception:
        if copied:
            import shutil
            shutil.rmtree(copied,ignore_errors=True)
        raise

