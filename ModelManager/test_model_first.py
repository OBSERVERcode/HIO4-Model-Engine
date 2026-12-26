"""Model-first batch policy. Exercise real temporary SQLite merge and reopen."""
from test_scan_relations import fixture,Path,tempfile,os,open_db,initialize,load,dispatch_preparation


def check(work):
    from hio4_bindings import sync_bindings
    from project_layers import LINKS, IDENTITY
    assert 'model_route_links' in LINKS and 'model_route_links' not in IDENTITY
    unit=dict(family_uid='f',reality_role='recon_vehicle',
              model_route_links={'utt':dict(role='recon_vehicle',archetype='wheeled_tank_chassis')})
    other=dict(family_uid='f',reality_role='recon_vehicle')
    config=dict(model_import=dict(host_kind='utt'))
    test=dict(project=config,models=[unit,other],families=[dict(family_uid='f')],routes=[
        dict(route_uid='usual',archetype='armored_car_equipment',definition_verified=True,reality_roles=['recon_vehicle']),
        dict(route_uid='saved',archetype='wheeled_tank_chassis',definition_verified=True,reality_roles=[])])
    config['role_links']={h:{'recon_vehicle':['usual']} for h in ['utt','vanilla']}
    for kind in ['utt','vanilla','utt']:
        config['model_import']['host_kind']=kind
        sync_bindings(test)
        assert unit['route_uid']==('saved' if kind=='utt' else 'usual')
        assert other['route_uid']=='usual' and unit['reality_role']=='recon_vehicle'
    test['routes'].append(dict(test['routes'][1],route_uid='collision'))
    sync_bindings(test)
    assert unit['host_unmapped'] and not unit['route_uid']
    test['routes']=[test['routes'][0]]
    config['deleted_route_ids']=[r['route_uid'] for r in __import__('hio4_host_profiles').PROFILES['utt']['routes']]
    sync_bindings(test)
    assert unit['host_unmapped'] and not unit['route_uid']
    unit.pop('model_route_links')
    sync_bindings(test)
    assert unit['route_uid']=='usual'
    from hio4_designation import normalize_labels
    titles=['B1 bis重型坦克','B1“半人马座”轮式突击炮','A109CM武装直升机','A129武装直升机',
            'B1 半人马座','A9 巡洋坦克','A10 巡洋坦克','A13 Mk Ⅰ','A13 Mk Ⅱ',
            'F9F舰载战斗机','F2H舰载战斗机','SU-122-54自行火炮']
    labels=dict(models=[dict(name_zh=z) for z in titles+['F16战斗机','A10 雷电 Ⅱ','B1轰炸机','Su27战斗机']])
    normalize_labels(normalize_labels(labels))
    assert [m['name_zh'] for m in labels['models']]==titles+['F-16战斗机','A-10 雷电 Ⅱ','B-1轰炸机','Su-27战斗机']
    helicopters=dict(models=[dict(is_base=True,name_en='AS565 Panther',name_zh='AS565 黑豹'),
                             dict(is_base=True,name_en='T129 ATAK',name_zh='T129 攻击直升机'),
                             dict(is_base=True,name_en='T90',name_zh='T90')])
    normalize_labels(normalize_labels(helicopters))
    assert [(m['name_en'],m['name_zh'],m['series_name']) for m in helicopters['models']]==[
        ('AS565 Panther','AS565 黑豹','AS565'),('T129 ATAK','T129 攻击直升机','T129'),('T-90','T-90','T-90')]
    os.environ['HIO4_STUDIO_DATA']=str(work)
    root=work/'source'
    fixture(root)
    (root/'descriptor.mod').write_text('name="Model test"','utf8')
    (work/'base').mkdir()
    (root/'gfx/entities/alias.asset').write_text("""
entity={ name=alias_a_entity pdxmesh=trace_mesh }
entity={ name=alias_b_entity pdxmesh=trace_mesh }
entity={ name=different_entity pdxmesh=trace_mesh scale=2 }
entity={ name=bound_entity pdxmesh=trace_mesh }
entity={ name=no_icon_entity pdxmesh=trace_mesh }
""")
    (root/'gfx/interface/equipmentdesigner/graphic_db/mixed.txt').write_text("""
USA={ medium_tank_chassis_1={
 pool={models={bound_entity} icons={gfx/interface/equipmentdesigner/two.dds}}
 pool={models={no_icon_entity}}
 pool={icons={gfx/interface/equipmentdesigner/spare.dds}}
} }
""")
    path=work/'db/project.sqlite'
    db=open_db(path)
    initialize(db,'test')
    def run(action,rev,**args):
        return dispatch_preparation(db,dict(action='preparation_'+action,preparation_revision=rev,**args))
    draft=run('scan',0,source_path=str(root),dependency_roots=[str(work/'base')])
    models={m['source_entity']:m for m in draft['state']['models']}
    assert 'alias_b_entity' not in models and 'different_entity' in models
    assert models['alias_a_entity']['source_inventory']['aliases'][0]['entity']=='alias_b_entity'
    assert draft['catalog']['duplicates']>=1
    assert len(models)==len(draft['state']['models'])
    assert all(m['source_entity'].endswith('_entity') for m in models.values())
    assert models['alias_a_entity']['source_inventory']['aliases'][0]['source_relinks']
    for name,m in models.items():
        m['import_selected']=name in ('alias_a_entity','trace_B_entity','bound_entity','no_icon_entity')
        if name in ('bound_entity','no_icon_entity'):
            m.update(author='fixture',routes_unlocked=True)
            m['pending_family']['first_service_year']=1939
    assert models['bound_entity']['route_uid'] and models['no_icon_entity']['route_uid']
    draft=run('save',draft['revision'],state=draft['state'])
    result=run('merge',draft['revision'],revision=0,keep_position=True)
    assert result['merged']==4 and result['icons_bound']==2,result['merged']
    db.close()
    db=open_db(path)
    saved=load(db)
    for m in saved['models']:
        active=m['source_entity'] in ('bound_entity','no_icon_entity')
        assert bool(m['enabled'])==active and bool(m.get('route_uid'))==active,m['source_entity']
        if not active:assert m['major_class']=='X'
    clear=run('clear',result['preparation']['revision'])
    again=run('scan',clear['revision'],source_path=str(root),dependency_roots=[str(work/'base')])
    for m in again['state']['models']:
        m['import_selected']=m['source_entity'] in ('alias_a_entity','bound_entity')
        if m['source_entity']=='bound_entity':
            m.update(author='fixture',routes_unlocked=True)
            m['pending_family']['first_service_year']=1939
    again=run('save',again['revision'],state=again['state'])
    repeated=run('merge',again['revision'],revision=saved['project']['revision'])
    assert repeated['merged']==0 and repeated['duplicates']==2
    assert len(load(db)['models'])==4
    db.close()
    print('PASS aliases, scale, isolated icon, mixed classification and reopen')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder:check(Path(folder))
