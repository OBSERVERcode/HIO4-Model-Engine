"""A reviewed role only follows a verified material and declaration context."""
import copy,json,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'kernel'))
from reality_knowledge import CATALOG,apply_confirmed,material_signature,context_key,digest
from hio4_host_profiles import ROLES
from scan_inference import review_queue


def audit():
    data=json.loads(CATALOG.read_text('utf8'))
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
    (root/'paint.dds').write_bytes(b'other paint')
    assert run(original)['different_asset']==1
    (root/'paint.dds').unlink()
    assert run(original)['different_asset']==1
    assert m['reality_role']=='ifv' and list(review_queue([m]))
    print('PASS exact match, no propagation, registration, paint, country, manual, missing role and ambiguity')


if __name__=='__main__':
    audit()
    with tempfile.TemporaryDirectory() as temp:check(Path(temp).resolve())
