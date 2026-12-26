"""Direct management import never writes the legacy preparation or a second project."""
import os
from pathlib import Path
import tempfile
from unittest.mock import patch
from zipfile import ZipFile
from test_scan_relations import fixture
from hio4_core import initialize, open_db, load, save, undo
from batch_import import import_models, complete
from hio4_preparation import read


def test(root):
    source=root/'trace'
    fixture(source)
    # A missing mesh should be reported without discarding eight usable entries.
    asset=source/'gfx/entities/trace.asset'
    with asset.open('a',encoding='utf8') as f:
        f.write('\nentity = { name = broken_entity pdxmesh = missing_mesh }\n')
    db=open_db(root/'project.sqlite')
    try:
        initialize(db,'Direct')
        master=load(db)
        read(db,master)
        db.execute("INSERT INTO preparation VALUES (1,?)",('legacy-sentinel',))
        db.commit()
        q=dict(project_uid=master['project']['project_uid'],revision=0,source_path=str(source),appearance_scope='all')
        for update in [dict(project_uid='wrong'),dict(revision=7),dict(source_path=str(source/'missing'))]:
            try:import_models(db,{**q,**update})
            except (ValueError,FileNotFoundError):pass
            else:raise AssertionError(update)
        assert load(db)['project']['revision']==0
        # UI imports first work on a detached copy. Invalid or stale results
        # must leave the working copy (including its undo stack) untouched.
        from rendered_icons import finish_import
        staged_path=root/'render.sqlite'
        staged=open_db(staged_path)
        try:
            db.backup(staged)
            report=import_models(staged,q)
        finally:staged.close()
        ids=report['model_ids']
        job=dict(staged=str(staged_path),operation='batch_import',ids=ids,revision=0,icons={},flags=True)
        for update in [dict(icons={'other':'image'}),dict(icons={ids[0]:'data:image/png;base64,AA=='}),
                       dict(revision=5)]:
            try:finish_import(db,master,dict(job,**update))
            except ValueError:pass
            else:raise AssertionError(update)
            assert load(db)==master
        # No valid render is still a valid model import.
        finish_import(db,master,job)
        assert load(db)['project']['icon_flags'] is True
        print('PASS staged model IDs, invalid PNG, revision guard and missing images')
        print(report['added'],report['blocked'])
        assert report['added']==report['unsigned']==report['unclassified']==8
        assert [m['entity'] for m in report['blocked']]==['broken_entity']
        state=load(db)
        assert all(not m['enabled'] for m in state['models'])
        assert all(f['major_class']=='X' for f in state['families'])
        assert not undo(db,1)['models']
        assert len(undo(db,2,redo=True)['models'])==8
        state=load(db)
        state['models'][0].update(name_en='Manual',author='Author')
        save(db,state,'manual',3)
        again=import_models(db,{**q,'revision':4})
        assert again['duplicates']==8 and again['added']==0
        state=load(db)
        assert state['project']['revision']==4 and len(state['models'])==8
        assert any(m['author']=='Author' and m['name_en']=='Manual' for m in state['models'])
        assert db.execute('SELECT payload FROM preparation').fetchone()==('legacy-sentinel',)
        assert not (root/'projects').exists()

        from copy import deepcopy
        from hio4_physical import link_entity
        target,other=state['models'][:2]
        before=deepcopy(state)
        config=dict(model_uid=target['model_uid'],source_path=str(source),entity=other['source_entity'])
        for change in [dict(model_uid='missing'),dict(entity='broken_entity'),dict(entity=['a','b'])]:
            try:link_entity(state,db,{**config,**change},[])
            except ValueError:pass
            else:raise AssertionError(change)
            assert state==before
        report=link_entity(state,db,config,[])
        assert report['files'] and target['source_recipe']==other['source_recipe']
        save(db,state,'physical_import',4)
        updated=load(db)
        assert len(updated['models'])==8
        assert updated['models'][1:]==before['models'][1:]
        for field in ('model_uid','family_uid','name_en','author','route_uid','enabled'):
            assert updated['models'][0].get(field)==before['models'][0].get(field)
        assert undo(db,5)['models']==before['models']
        assert db.execute('SELECT payload FROM preparation').fetchone()==('legacy-sentinel',)
        print('PASS current model link, identity, shared entity, failure, undo and draft isolation')
        print('PASS stale request, unclassified, no author, partial resource, undo/redo, duplicate and legacy isolation')
    finally:db.close()
    files=[str(p) for p in source.rglob('*') if p.is_file() and p.suffix in ('.asset','.gfx','.mesh')]
    db=open_db(root/'files'/'project.sqlite')
    try:
        initialize(db,'Files')
        picked=dict(q,source_path='',source_files=files,project_uid=load(db)['project']['project_uid'])
        report=import_models(db,picked)
        assert report['added']>0 and report['blocked']
        assert import_models(db,dict(picked,revision=1,source_files=files[::-1]))['added']==0
        staging=root/'files'/'selected_files'
        owned=set(staging.iterdir())
        assert len(owned)==1
        try:import_models(db,dict(picked,revision=1,source_files=[str(root/'project.sqlite')]))
        except ValueError:pass
        else:raise AssertionError('invalid file accepted')
        assert set(staging.iterdir())==owned
        print('PASS selected files, reversed order duplicates, invalid input cleanup')
    finally:db.close()
    archive=root/'trace.zip'
    with ZipFile(archive,'w') as z:
        for f in source.rglob('*'):
            if f.is_file():z.write(f,f.relative_to(source))
    for label,options in [('source',{}),('zip',dict(source_path=str(archive))),('files',dict(source_path='',source_files=files))]:
        db=open_db(root/'selection'/label/'project.sqlite')
        try:
            initialize(db,'Select')
            request=dict(q,**options,project_uid=load(db)['project']['project_uid'])
            for invalid in ([],['old_entity'],['trace_A_entity','old_entity'],'trace_A_entity'):
                try:import_models(db,dict(request,batch_entities=invalid))
                except ValueError:pass
                else:raise AssertionError(invalid)
                assert load(db)['project']['revision']==0
            wanted=['trace_direct_entity','trace_B_entity'] if label!='files' else ['trace_B_entity']
            report=import_models(db,dict(request,batch_entities=wanted))
            assert not report['blocked'] and report['added']==len(wanted),report['blocked']
            assert {m['source_entity'] for m in load(db)['models']}==set(wanted)
            target=load(db)['models'][0]
            print('PASS selective import, empty and stale selection',label)
        finally:db.close()
        from hio4_bridge import dispatch
        folder=root/'selection'/label
        config=dict(mode='entity',model_uid=target['model_uid'],entity='trace_B_entity',
                    source_path=request['source_path'],source_files=request.get('source_files',[]))
        job=dict(action='physical_import',db=str(folder/'project.sqlite'),config=config,revision=1)
        before=set(folder.glob('selected_files/*'))
        try:dispatch(dict(job,config=dict(config,entity='broken_entity')))
        except ValueError:pass
        else:raise AssertionError('invalid entity linked')
        assert set(folder.glob('selected_files/*'))==before
        result=dispatch(job)
        models=result['snapshot']['state']['models']
        linked=next(m for m in models if m['model_uid']==target['model_uid'])
        assert len(models)==len(wanted) and linked['source_entity']==config['entity']
        assert linked['name_en']==target['name_en'] and Path(linked['source_recipe']['source_path']).is_dir()
        print('PASS physical import via bridge, failed link cleanup and original identity',label)
    db=open_db(root/'sub'/'project.sqlite')
    try:
        initialize(db,'ZIP')
        q.update(source_path=str(archive),project_uid=load(db)['project']['project_uid'])
        report=import_models(db,q)
        assert report['added']==8
        owned=root/'sub'/'selected_files'
        folders=set(owned.iterdir())
        assert len(folders)==1
        assert import_models(db,dict(q,revision=1))['added']==0
        assert set(owned.iterdir())==folders
        undo(db,1)
        assert all(Path(m['source_recipe']['source_path']).is_dir() for m in undo(db,2,redo=True)['models'])
        print('PASS ZIP, duplicate cleanup and retained redo sources')
    finally:db.close()


def review(root):
    from hio4_preparation import dispatch_preparation
    db=open_db(root/'review.sqlite')
    try:
        initialize(db,'Review')
        main=load(db)
        request=dict(project_uid=main['project']['project_uid'],revision=0,source_path=str(root/'trace'),appearance_scope='all')
        try:import_models(db,dict(request,single=True))
        except ValueError as exc:assert '一个型号' in str(exc)
        else:raise AssertionError('single accepted multiple rows')
        summary=import_models(db,dict(request,action='batch_stage',preparation_revision=0))
        assert summary['staged']==9 and not load(db)['models']
        pending=read(db,main)
        chosen=[m for m in pending['state']['models'] if m['import_selected']]
        assert len(chosen)==8
        for m in chosen[:2]:m['author']='Bulk'
        pending=dispatch_preparation(db,dict(action='preparation_save',state=pending['state'],preparation_revision=1))
        ids=[m['model_uid'] for m in chosen[:2]]
        commit=dict(request,staged_ids=ids,preparation_revision=pending['revision'])
        for patch in [dict(staged_ids=['unknown']),dict(preparation_revision=1),dict(single=True)]:
            try:import_models(db,dict(commit,**patch))
            except ValueError:pass
            else:raise AssertionError(patch)
        result=import_models(db,commit)
        assert set(result['model_ids'])==set(ids)
        live=load(db)
        assert live['project']['revision']==1 and all(m['author']=='Bulk' for m in live['models'])
        left=complete(db,dict(commit,ids=ids+[chosen[2]['model_uid']]))
        assert len(left['state']['models'])==7
        other=chosen[2]['model_uid']
        result=import_models(db,dict(commit,revision=1,preparation_revision=left['revision'],staged_ids=[other],copy_assets=True))
        assert result['model_ids']==[other]
        copied=next(m for m in load(db)['models'] if m['model_uid']==other)
        assert copied['source_uid']!=live['models'][0]['source_uid']
        assert Path(copied['source_recipe']['source_path']).is_dir()
        assert len(undo(db,2)['models'])==2
        assert len(undo(db,3,redo=True)['models'])==3
        print('PASS single limit, review draft, selected import, stale guard, remaining rows, asset copy and undo')
    finally:db.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as path, patch.dict(os.environ,HIO4_STUDIO_DATA=path),patch('hio4_game_install.find_game_root',return_value=''):
        test(Path(path))
        review(Path(path))
