"""Verify classified-but-unmapped imports, independent storage and legacy migration."""
from test_scan_relations import fixture,Path,tempfile,os,open_db,initialize,dispatch_preparation,load
from hio4_core import save,undo,empty_project
from hio4_portable import storage_dumps,utt_root
from hio4_preparation import can_classify,can_bind
from hio4_host_profiles import roles_by_id,ROLES
from project_layers import read_layer
from contextlib import closing
import copy


def check(root):
    os.environ.update(HIO4_MANAGER_DATA=str(root),HIO4_STUDIO_DATA=str(root))
    path=root/'catalog.sqlite'
    source=root/'fixture'
    fixture(source)
    (root/'base').mkdir()
    (source/'gfx/entities/fighter.asset').write_text('entity={name=USA_fighter_4_entity pdxmesh=trace_mesh}')
    with closing(open_db(path)) as db:
        state=empty_project('legacy')
        state['project'].pop('reality_snapshot',None)
        state['project']['role_links']={'vanilla':{'fighter':[]}}
        state['project']['custom_future_field']={'new':True}
        raw=storage_dumps(state,ensure_ascii=False)
        with db:db.execute('INSERT INTO state VALUES(1,?)',(raw,))
        main=load(db)
        assert db.execute('SELECT payload FROM state').fetchone()[0]==raw
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='project_layers'").fetchone()
        def run(action,version,**data):
            return dispatch_preparation(db,dict(action='preparation_'+action,preparation_revision=version,**data))
        draft=run('scan',0,source_path=str(source),dependency_roots=[str(root/'base')])
        model=next(m for m in draft['state']['models'] if m['source_entity']=='USA_fighter_4_entity')
        assert model['reality_role']=='fighter' and model['host_unmapped'] and not model['route_uid']
        assert can_classify(model) and not can_bind(model) and not can_classify({'route_uid':'game'})
        for m in draft['state']['models']:m.update(import_selected=m is model,author='Fixture')
        fact={'countries':['美国'],'model':'Fixture'}
        model.update(reality_fact=fact,year_proof='test',year_reference='source',first_service_year=1940)
        draft=run('save',draft['revision'],state=draft['state'])
        def draft_hash():
            return db.execute("SELECT sha256 FROM project_layers WHERE scope='preparation' AND layer='model_catalog'").fetchone()[0]
        initial=draft_hash()
        for kind in ('utt','vanilla'):
            main=load(db)
            main['project']['model_import'].update(host_kind=kind,host_path=str(utt_root()) if kind=='utt' else '')
            save(db,main,'switch draft',main['project']['revision'])
            draft=run('load',0)
            current=next(m for m in draft['state']['models'] if m['model_uid']==model['model_uid'])
            assert current['reality_role']=='fighter' and bool(current['route_uid'])==(kind=='utt')
            run('save',draft['revision'],state=draft['state'])
            draft=run('load',0)
            assert initial==draft_hash()
        assert run('merge',draft['revision'],revision=load(db)['project']['revision'],keep_position=True)['merged']==1
        saved=load(db)
        uid=model['model_uid']
        def fingerprint():
            return db.execute("SELECT sha256 FROM project_layers WHERE scope='state' AND layer='model_catalog'").fetchone()[0]
        old=fingerprint()
        def verify(s,mapped):
            m,=s['models']
            assert m['model_uid']==uid and m['reality_role']=='fighter' and bool(m['route_uid'])==mapped
            assert bool(m.get('host_unmapped'))!=mapped
            assert s['project']['custom_future_field']=={'new':True}
            assert m['reality_fact']==fact and m['first_service_year']==1940
            c=read_layer(db,'state','model_catalog')
            assert 'route_uid' not in c['models'][uid] and 'routes' not in c
            assert 'role_links' in read_layer(db,'state','host_links')['project']
            assert fingerprint()==old
        verify(saved,False)
        for kind in ('utt','vanilla'):
            saved['project']['model_import'].update(host_kind=kind,host_path=str(utt_root()) if kind=='utt' else '')
            saved['project']['export_settings']={'author':'Test'}
            save(db,saved,'switch',saved['project']['revision'])
            saved=load(db)
            verify(saved,kind=='utt')
        undo(db)
        verify(load(db),True)
        undo(db,redo=True)
        verify(load(db),False)
        for restore in (True,False):
            current=load(db)
            overrides=current['project']['role_links']['vanilla']
            if restore:del overrides['fighter']
            else:overrides['fighter']=[]
            save(db,current,'edit host mapping',current['project']['revision'])
            verify(load(db),restore)
        # A custom classification must also cross a project boundary on its own.
        from project_transfer import transfer
        custom=dict(id='custom_air',code='TEST',major='A',group='本地类别',name='测试用途',branch='air')
        saved=load(db)
        saved['project'].setdefault('reality_catalog',[]).append(custom)
        save(db,saved,'new role',saved['project']['revision'])
        run('clear',run('load',0)['revision'])
        draft=run('scan',run('load',0)['revision'],source_path=str(source),dependency_roots=[str(root/'base')])
        selected=copy.deepcopy(next(m for m in draft['state']['models'] if m['source_entity']=='USA_fighter_4_entity'))
        selected.update(reality_role=custom['id'],import_selected=True)
        other_path=root/'other'/'project.sqlite'
        with closing(open_db(other_path)) as other:
            initialize(other,'other')
            target=load(other)['project']
            result=transfer(db,dict(target=str(other_path),target_uid=target['project_uid'],
                  target_revision=target['revision'],state=dict(models=[selected]),keep_position=True,
                  revision=load(db)['project']['revision'],preparation_revision=draft['revision']))
            assert result['merged']==1
            copied=load(other)
            assert roles_by_id(copied['project'])[custom['id']]==custom
            assert copied['models'][0]['host_unmapped'] and copied['models'][0]['reality_role']==custom['id']
        before=ROLES['fighter']
        try:
            ROLES['fighter']={**before,'major':'Z','name':'future'}
            assert roles_by_id(load(db)['project'])['fighter']['major']==before['major']
        finally:ROLES['fighter']=before
        with db:db.execute("UPDATE project_layers SET version=99 WHERE layer='host_links' AND scope='state'")
        identity=read_layer(db,'state','model_catalog')['models'][uid]
        assert identity['reality_role']=='fighter'
        assert identity['reality_fact']==fact and identity['year_reference']=='source' and identity['year_proof']=='test'
        try:load(db)
        except ValueError as exc:assert 'host_links' in str(exc)
        else:raise AssertionError('newer mapping version accepted')
    print('PASS legacy read, first commit, unmapped import, host isolation, mapping edits, custom transfer, catalog digest, undo/redo, independent layer versions')


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as work:check(Path(work))
