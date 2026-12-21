"""End-to-end registry import. Run with python -B -X utf8 test_unified.py [report.csv]."""
import sys, tempfile, os, copy
from pathlib import Path
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME/'kernel'))
from hio4_core import load, open_db, initialize
from hio4_preparation import read, dispatch_preparation
from hio4_portable import utt_root,game_root
from project_from_preparation import create
from project_transfer import transfer
from hio4_asset_resources import asset_action
from plugin_export import export

import csv,hashlib
from hio4_tier_plan import project_plan
from hio4_core import validate
def verify(state,root,oracle):
    cards=[r.split('\t') for r in (root/'hio4/cards.tsv').read_text('utf-8-sig').splitlines()]
    ref=list(csv.DictReader(oracle.open(encoding='utf-8-sig')))
    assert len(cards)==len(ref)==166
    import re
    declared={entity:clone for p in (root/'gfx').rglob('*.asset') for clone,entity in
              re.findall(r'clone\s*=\s*"([^"]+)"\s+name\s*=\s*"([^"]+)"',p.read_text(encoding='utf-8-sig'))}
    rows={m['source_entity']:m for m in state['models'] if not m.get('deleted')}
    assert len(rows)==len(state['models'])==166
    assert not validate(state),validate(state)[:3]
    plan=project_plan(state,strict=True)
    icons={i['model_uid']:i for i in state['icons']}
    resources={r['resource_uid']:r for r in state['resources']}
    sources={x['source_uid']:Path(x['root_path']) for x in state['sources']}
    assert len(plan)==len(icons)==len(state['icons'])==166
    report=[]
    for (eq,role,base,entity,icon,w),origin in zip(cards,ref):
        m=rows[entity]
        assert m['source_recipe']['entity']==entity and declared[entity]==origin['实体']
        uid=m['model_uid']
        slot=plan[uid,'USA',role]
        i=icons[uid]
        resource=resources[i['resource_uid']]
        path=sources[i['source_uid']]/resource['relative_path']
        assert slot['equipment']==eq==origin['装备'] and slot['technology'] in origin['解锁'].split(','),(entity,slot,origin)
        assert i['relative_path']==icon==origin['图标'] and i['archetype']==role,(i,icon)
        raw=path.read_bytes()
        assert raw[:4]==b'DDS ' and hashlib.sha256(raw).hexdigest()==resource['sha256']
        assert m['name_zh']==origin['简中'] and m['name_en']==origin['英文'],(m['name_zh'],m['name_en'],origin)
        assert m['source_inventory']['plugin_card']['weight']==int(w)
        assert role==m['source_inventory']['plugin_card']['archetype']
        assert slot['year']==int(origin['年代'])
        report.append([entity,declared[entity],m['name_zh'],m['name_en'],eq,role,slot['technology'],icon,resource['sha256'],w,'通过'])
    print('PASS reload',len(report),'groups',len(set(r[4] for r in report)),'DDS',len(resources),'unnumbered',sum(not m['numbering_member'] for m in rows.values()))
    return report

def test(work):
    root=HOME.parent/'tests/UTT_USA_Real/H4_UTT_USA_Real'
    os.environ['HIO4_STUDIO_DATA']=str(work)
    src=open_db(work/'src/project.sqlite')
    try:
        initialize(src,'UTT test',str(work/'out'),host_kind='utt',host_path=utt_root())
        draft=dispatch_preparation(src,dict(action='preparation_scan',source_path=str(root),preparation_revision=0,dependency_roots=[game_root()]))
        models=draft['state']['models']
        inv=draft['catalog']['resources']
        assert len(models)==166 and all(m['import_selected'] and m.get('route_uid') for m in models)
        assert inv['counts']=={'entity':166,'image':82} and inv['issues']==0,inv['counts']
        print('PASS shared inventory',inv['counts'],flush=True)
        dest=work/'new/project.sqlite'
        options=dict(state=draft['state'],revision=0,preparation_revision=draft['revision'])
        result=create(src,dict(options,target=str(dest)))
        assert result['merged']==166
        saved=open_db(dest)
        try:state=load(saved)
        finally:saved.close()
        report=verify(state,root,root.parent/'美国真实型号核对.csv')
        out=export(state,'USA',work/'export')
        assert out['cards']==166,out
        print('PASS plugin export',out['cards'],flush=True)
        extracted=asset_action(dict(draft['catalog']['resource_query'],action='asset_export',output_path=str(work),
            entries=[x for x in inv['entries'] if x['kind']=='image']))
        assert extracted['entries']==82 and not extracted['partial'],extracted
        print('PASS extracted icons',extracted,flush=True)
        target=work/'existing/project.sqlite'
        other=open_db(target)
        try:
            initialize(other,'Existing',str(work/'out2'),host_kind='utt',host_path=utt_root())
            for idx,keep,physical in [(0,True,False),(2,False,False),(4,True,True)]:
                t=load(other)
                selected=copy.deepcopy(models[idx])
                result=transfer(src,dict(options,target=str(target),target_uid=t['project']['project_uid'],
                    target_revision=t['project']['revision'],state={'models':[selected]},keep_position=keep,copy_assets=physical))
                assert result=={'merged':1,'icons_bound':1},result
                t=load(other)
                m=next(m for m in t['models'] if m['source_entity']==selected['source_entity'])
                icon=next(i for i in t['icons'] if i['model_uid']==m['model_uid'])
                assert bool(m.get('route_uid'))==keep and m['enabled']==keep
                assert icon['relative_path']==selected['source_inventory']['plugin_card']['icon']
                assert (Path(m['source_recipe']['source_path']).parent==target.parent/'selected_files')==physical
            assert len(t['models'])==3 and len(t['icons'])==3
            assert not load(src)['models'] and len(read(src,load(src))['state']['models'])==166
            print('PASS incremental imports, retain / clear position and independent copy',flush=True)
        finally:other.close()
        import sqlite3
        existing=work/'existing-library/project.sqlite'
        db=open_db(existing)
        original=sqlite3.connect((HOME/'data/project.sqlite').as_uri()+'?mode=ro',uri=True)
        try:
            original.backup(db)
            t=load(db)
            ids={m['model_uid'] for m in t['models']}
            row=next(m for m in models if m['source_inventory']['plugin_card']['equipment']=='heavy_mechanized_equipment_4')
            if not any(m.get('source_entity')==row['source_entity'] for m in t['models']):
                before=read(db,t)
                result=transfer(src,dict(options,target=str(existing),target_uid=t['project']['project_uid'],
                    target_revision=t['project']['revision'],state={'models':[row]},keep_position=True))
                updated=load(db)
                assert ids.issubset({m['model_uid'] for m in updated['models']})
                assert len(updated['models'])==len(ids)+1 and result['icons_bound']==1
                assert read(db,updated)['revision']==before['revision']
                print('PASS existing library',len(ids),'->',len(updated['models']),flush=True)
        finally:
            original.close()
            db.close()
        # Re-open the same batch from a ZIP and check staging cleanup after the scan.
        from zipfile import ZipFile
        from hio4_bridge import dispatch
        archive=work/'mod.zip'
        with ZipFile(archive,'w') as z:
            for f in root.rglob('*'):
                if f.is_file():z.write(f,'package/'+f.relative_to(root).as_posix())
        clear=dispatch_preparation(src,dict(action='preparation_clear',preparation_revision=draft['revision']))
        src_path=work/'src/project.sqlite'
        batch=dispatch(dict(action='preparation_scan',db=str(src_path),source_path=str(archive),preparation_revision=clear['revision']))
        assert len(batch['state']['models'])==166 and batch['catalog']['resources']['counts']['image']==82
        stage=Path(batch['catalog']['staged_roots'][0])
        assert stage.is_dir()
        dispatch_preparation(src,dict(action='preparation_clear',preparation_revision=batch['revision']))
        assert not stage.exists() and archive.is_file()
        print('PASS ZIP scan and discard',flush=True)
        return report
    finally:src.close()


if __name__=='__main__':
    with tempfile.TemporaryDirectory(prefix='h4-verify-') as folder:
        result=test(Path(folder))
    if len(sys.argv)>1:
        with open(sys.argv[1],'w',newline='',encoding='utf-8-sig') as f:
            writer=csv.writer(f)
            writer.writerow(['模型实体','引用原实体','中文名','英文名','装备','装备定位','科技','图标','图标 SHA-256','登记权重（百分位整数）','核对结果'])
            writer.writerows(result)

