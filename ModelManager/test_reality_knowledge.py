"""A reviewed role only follows a verified material and declaration context."""
import copy,json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))
from reality_knowledge import CATALOG,apply_confirmed,material_signature,context_key,digest
from hio4_host_profiles import ROLES
from scan_inference import review_queue


def check_reference_names(names):
    """Browsing a reference must never count as a matching asset registration."""
    from reality_knowledge import apply_year
    from urllib.parse import urlsplit

    required = {'short', 'full', 'country', 'status', 'source', 'url',
                'year', 'year_basis', 'year_source', 'year_status'}
    for key, item in names.items():
        assert required <= item.keys() and item['short'] and item['full'], key
        assert bool(item.get('year_context')) == bool(item.get('year_material')), key
        if item.get('year_kind') and not item.get('year_context'):
            assert type(item['year']) is int and item['year_basis'], key
            for field in ('url', 'year_source'):
                url = urlsplit(item[field])
                assert url.scheme in ('http', 'https') and url.hostname, (key, field)

    cases = [
        ('Chengdu J-20', '中国', '歼-20', 2018),
        ('Nimitz-class aircraft carrier', '美国', '尼米兹', 1975),
        ('T-34', '苏联', '中型坦克', 1940),
        ('Sukhoi Su-57', '俄罗斯', '苏-57', 2020),
        ('Supermarine Spitfire', '英国', '喷火', 1938),
        ('Dassault Rafale', '法国', '阵风', 2001),
        ('Messerschmitt Me 262', '德国', '喷气', 1944),
        ('Yamato-class battleship', '日本', '大和级', 1941),
        ('Italian aircraft carrier Cavour', '意大利', '加富尔', 2008),
    ]
    for key, country, label, year in cases:
        item = names[key]
        assert item['country'] == country and label in item['full'], key
        assert item['year'] == year and item['year_kind'] and item['year_basis'], key
        assert item['year_source'].startswith('https://') and item['url'].startswith('https://'), key
        model, trace = {'pending_family': {}}, {}
        apply_year(model, trace, {'material': 'sample'}, {'designation': key, 'context': 'other'}, names)
        assert model == {'pending_family': {}} and not trace, key
    assert (names['Panzer VIII Maus']['year'],names['Panzer VIII Maus']['year_kind']) == (1943,'原型')
    assert names['J-10C']['parent']=='Chengdu J-10'
    assert all(type(r['year']) is int and 1800<=r['year']<=2200 for r in names.values())
    assert names['Marder 2 (prototype)']['year']==1991
    assert names['Type 076 amphibious assault ship']['year_kind']=='下水'
    assert names['Y-20B']['parent']=="Xi'an Y-20"
    assert names['E-50 Jagdpanzer']['year_kind']=='系列估年'
    assert names['E-10 light tank camouflage']['year']==names['E-10 light tank grey']['year']
    for batch, count in [('八国补年',113),('八国改型',400),('旧库补年',58),('补充载具',99),('补充改型',101)]:
        items=[(k,r) for k,r in names.items() if r.get('update_batch')==batch]
        assert len(items)==count
        for key,item in items:
            assert item['year_kind'] and not item.get('year_material') and not item.get('year_context'),key
            if item['year_kind']=='系列估年':
                assert item['year_status']=='估算待核',key
            if batch in ('八国改型','补充改型'):
                assert item['parent'] in names and item['parent']!=key,key
            model,trace={'pending_family':{}},{}
            apply_year(model,trace,{'material':'sample'},{'designation':key,'context':'other'},names)
            assert model=={'pending_family':{}} and not trace,key
    from io import BytesIO
    from hio4_exchange import knowledge_workbook,read_xlsx
    rows=read_xlsx(BytesIO(knowledge_workbook(names)))['型号与年份']
    assert [r['型号'] for r in rows]==list(names)
    for row,item in zip(rows,names.values()):
        assert row.get('参考年份','')==str(item['year'] or ''),row
        assert row.get('所属系列','')==item.get('parent',''),row
        assert row.get('更新批次','')==item.get('update_batch',''),row
        assert row.get('年份口径','')==item.get('year_kind',''),row
        assert row.get('年份来源','')==item.get('year_source',''),row
    assert names['Queen Elizabeth-class battleship']['year'] != names['Queen Elizabeth-class aircraft carrier']['year']
    print('PASS reference dates, variants, workbook, namesake ships and no automatic dates')


def audit():
    data=json.loads(CATALOG.read_text('utf8'))
    from reality_knowledge import knowledge_library
    snapshot=knowledge_library()
    raw=json.loads(CATALOG.with_name('designation_knowledge.json').read_text('utf-8-sig'),
                   object_pairs_hook=unique_keys)
    assert raw['version']==1 and raw['records']==snapshot['designations']
    check_reference_names(snapshot['designations'])
    assert data['records']==snapshot['classifications']
    assert all(snapshot[k] for k in ('roles','resources','appearances'))
    m=snapshot['designations']['M48 Patton']
    assert m['country']=='美国' and m['year']==1952 and m['year_basis']
    m['country']='changed'
    assert knowledge_library()['designations']['M48 Patton']['country']=='美国'
    reviewed=[(r,e,snapshot['designations'][e['designation']]) for r in data['records']
              for e in r['evidence'] if e.get('source')=='3861328072']
    assert len(reviewed)==96 and all(not e.get('tentative') for _,e,_ in reviewed)
    models={e['entity']:(r['role'],e['country'],e.get('series_name')) for r,e,_ in reviewed}
    assert models['豹2A7HU 主战坦克']==('mbt','HUN','Leopard 2')
    assert models['89式步战车'][:2]==('ifv','PRC')
    assert models['武直-9G'][:2]==('attack_helicopter','PRC')
    assert models['斯特赖克']==('wheeled_apc','USA','Stryker')
    assert models['87式自行反坦克炮'][:2]==('tank_destroyer','PRC')
    from reality_knowledge import apply_year
    undated={'M270':('mlrs','USA'),'M142“海马斯”':('mlrs','USA'),'TOS-1A':('mlrs','SOV'),
             'ZBL-08':('wheeled_ifv','PRC'),'近SAM':('sam_vehicle','JAP'),'AH-64A“阿帕奇”':('attack_helicopter','USA')}
    assert {e['entity'] for _,e,i in reviewed if not i.get('year_context')}==set(undated)
    for entry,fact,info in reviewed:
        if fact['entity'] in undated:
            assert models[fact['entity']][:2]==undated[fact['entity']]
            empty={'pending_family':{}}
            apply_year(empty,{},entry,fact,snapshot['designations'])
            assert empty=={'pending_family':{}}
            continue
        assert info['year_source'].startswith(('https://','http://')) and info['year_kind']
        model=dict(source_inventory={'suggested_year':1922},pending_family={'first_service_year':1922})
        trace={}
        apply_year(model,trace,entry,fact,snapshot['designations'])
        assert model['first_service_year']==model['pending_family']['first_service_year']==trace['year']==info['year']
        assert model['source_inventory']['suggested_year']==1922
        for mismatch in (dict(entry,material='changed'),entry):
            untouched=dict(pending_family={})
            apply_year(untouched,{},mismatch,dict(fact,context='other') if mismatch is entry else fact,snapshot['designations'])
            assert untouched==dict(pending_family={})
        manual=dict(pending_family={'first_service_year':2020})
        apply_year(manual,{},entry,fact,snapshot['designations'])
        assert manual==dict(pending_family={'first_service_year':2020})
    print('PASS 90 dated contexts, distinct material, registration and manual year protections')
    seen=set()
    assert data['version']==1 and data['records']
    ids=set()
    for r in data['records']:
        assert r['role'] in ROLES and r['id']==digest([r['material'],r['role']])
        assert r['evidence'] and r['id'] not in ids
        ids.add(r['id'])
        for e in r['evidence']:
            key=(r['material'],e['context'])
            assert key not in seen and e['reason'] and e['designation']
            seen.add(key)
    print('PASS reviewed resources',len(ids),'registration contexts',len(seen))


def unique_keys(pairs):
    record = dict(pairs)
    assert len(record) == len(pairs), 'duplicate JSON key in designation knowledge'
    return record


def check(root):
    files=['model.mesh','paint.dds']
    for name in files:(root/name).write_bytes(name.encode())
    inv=dict(physical_files=[dict(layer=0,relative=n) for n in files],pdxmesh='body',
             classification=dict(mesh='model.mesh',conflicts=dict(role=['apc','ifv'])),status='resolved')
    m=dict(source_entity='A',model_uid='demo',pending_family=dict(country_uid='1'),
           classification_record=dict(tentative=True),source_inventory=inv,
           reality_role='ifv',role_origin='local',reference_game_positions=['mechanized'])
    original=dict(models=[m],countries=[dict(country_uid='1',source_tag='FIN')],project={})
    fact=dict(entity='A',country='FIN',context=context_key(m,'FIN'),designation='example',reason='fixture')
    record=dict(material=material_signature(inv,[root],{}),role='apc',id='demo',evidence=[fact])
    path=root/'facts.json'
    def publish(*items):path.write_text(json.dumps(dict(version=1,records=items)),'utf8')
    def run(data):return apply_confirmed(data,[root],path)
    publish(record)
    state=copy.deepcopy(original)
    assert run(state)['changed']==1 and not list(review_queue(state['models']))
    saved=state['models'][0]
    assert saved['reality_role']=='apc' and saved['classification_record']['knowledge']['previous']=='ifv'
    assert 'tentative' not in saved['classification_record']
    assert saved['reference_game_positions']==['mechanized'] and saved['source_inventory']==inv
    assert run(state)['applied']==0
    for field,value in [('source_entity','B'),('role_origin','manual'),('role_origin','ai_review'),
                        ('reference_game_positions',['another']),('source_mesh_override','changed.mesh')]:
        state=copy.deepcopy(original)
        state['models'][0][field]=value
        assert not run(state)['applied']
    state=copy.deepcopy(original)
    state['countries'][0]['source_tag']='SWE'
    assert not run(state)['applied']
    state=copy.deepcopy(original)
    state['project']['deleted_reality_ids']=['apc']
    assert run(state)['missing_role']==1
    state=copy.deepcopy(original)
    state['models'][0]['source_inventory']['status']='blocked'
    assert not run(state)['applied']
    publish(record,dict(record,role='ifv'))
    assert run(original)['ambiguous']==1
    publish(record)
    generic=copy.deepcopy(original)
    generic['countries'][0].update(source_tag='GEN',range_end=999)
    row=generic['models'][0]
    named=dict(fact,source_country='GEN',country='ISR',context=context_key(row,'GEN'),name_zh='示例')
    publish(dict(record,evidence=[named,dict(named,country='USA')]))
    assert run(generic)['ambiguous']==1 and len(generic['countries'])==1
    publish(dict(record,evidence=[dict(named,series_name='Example')]))
    for manual in (False,True):
        test=copy.deepcopy(generic)
        item=test['models'][0]
        if manual:item.update(series_name='Keep',manual_series=True)
        assert run(test)['applied']==1
        assert item['series_name']==('Keep' if manual else 'Example')
        if not manual:assert item['pending_family']['series_name']=='Example'
    publish(dict(record,evidence=[dict(named,tentative=True)]))
    assert run(generic)['applied']==1 and len(list(review_queue([row])))==1
    assert row['recipient_tag']=='ISR' and row['pending_family']['country_uid']==generic['countries'][1]['country_uid']
    assert row['name_zh']=='示例' and row['name_en']=='example'
    assert row['source_inventory']['classification']['country']=='ISR'
    assert row['reference_game_positions']==['mechanized'] and run(generic)['applied']==0
    assert not run(copy.deepcopy(original))['applied']
    publish(record)
    (root/'paint.dds').write_bytes(b'other paint')
    assert run(original)['different_asset']==1
    (root/'paint.dds').unlink()
    assert run(original)['different_asset']==1
    assert m['reality_role']=='ifv' and list(review_queue([m]))
    print('PASS exact match, no propagation, registration, paint, country, manual, missing role and ambiguity')


if __name__=='__main__':
    audit()
    with tempfile.TemporaryDirectory() as temp:check(Path(temp).resolve())
