"""Create a new database from selected preparation rows without consuming the batch."""
import project_layers
from pathlib import Path
import copy
import shutil
import uuid
from hio4_core import load, open_db, new_uid
from hio4_preparation import read, write, dispatch_preparation
from hio4_portable import storage_dumps

def create(source, query):
    main = load(source)
    draft = read(source, main)
    name = (query.get('name') or (draft.get('catalog') or {}).get('project_name') or next((x['name'] for x in draft['state']['sources'] if x.get('name')), 'Mod')).strip()[:100]
    if not name or len(name)>100:
        raise ValueError('请填写项目名称')
    if query.get('action')!='new_batch' and (query['revision']!=main['project']['revision'] or query['preparation_revision']!=draft['revision']):
        raise ValueError('项目或预备导入已变化，请刷新后重试')
    target = Path(query['target'])
    source_dir = Path(source.execute('PRAGMA database_list').fetchone()[2]).parent
    # Preserve the current catalog, routes and countries, without the old models or history.
    seed = copy.deepcopy(main)
    for key in ('families','sources','appearances','resources','attachments','icons','models','deployments'):
        seed[key]=[]
    seed['project'].update(project_uid=new_uid(),name=name,revision=0,output_dir=str(target.parent/'published'),
                           maintenance_output_dir=str(target.parent/'exports'))
    # A newly scanned Mod is not the packaged UTT sample, even when it targets UTT.
    for field in ('utt_assignment_version','utt_shared_naval','registration_review','preparation_hidden_families','host_links_027f','export_settings'):
        seed['project'].pop(field,None)
    seed['project'].pop('project_kind',None)
    seed['project']['mod_name']=name
    seed['project']['export_mode']='plugin'
    from hio4_numbering import extend_new_project_ranges
    extend_new_project_ranges(seed)
    if query.get('action')=='new_batch':
        seed['project']['project_kind']='batch'
        seed['project'].pop('batch_inputs',None)
        path=query.get('source_folder')
        files=query.get('source_files') or []
        if files or path:
            if files:
                if any(not Path(f).is_absolute() or not Path(f).is_file() for f in files):raise ValueError('请选择有效文件')
            elif not Path(path).is_absolute() or not (Path(path).is_dir() or (Path(path).is_file() and Path(path).suffix.lower()=='.zip')):
                raise ValueError('请选择有效的 Mod 目录或 ZIP')
            inputs=dict(path='' if files else str(Path(path).resolve()),fileMode=bool(files),fileText='\n'.join(files),
                        dependencies=[],game=seed['project'].get('game_root') or '')
            if query.get('game_entity'):inputs['gameEntity']=query['game_entity']
            seed['project']['batch_inputs']=inputs
        target.parent.mkdir(parents=True,exist_ok=False)
        try:
            db=open_db(target)
            try:
                with db:project_layers.insert_state(db,storage_dumps(seed,ensure_ascii=False))
            finally:db.close()
        except Exception:
            shutil.rmtree(target.parent)
            raise
        return dict(name=name)
    edited=query['state']
    if edited['project']['project_uid']!=main['project']['project_uid']:
        raise ValueError('项目身份不匹配')
    selected=[m for m in edited['models'] if m.get('import_selected') and not m.get('deleted')]
    if not selected:
        raise ValueError('请选择至少一个完整型号')
    local_families={m.get('pending_family',{}).get('family_uid') for m in selected if not m.get('target_family_uid')}
    for m in selected:
        target_family=m.get('target_family_uid')
        if not target_family:continue
        if any(f['family_uid']==target_family for f in main['families']):
            raise ValueError('所选改型依赖原项目家族，请改为本批基础型号后再新建项目')
        if target_family not in local_families:
            raise ValueError('请同时选择本批家族的基础型号合并')
    # A partial, unselected row must not prevent importing another complete family.
    edited['models']=selected
    ids={x['model_uid'] for x in selected}
    used={m['source_uid'] for m in draft['state']['models'] if m['model_uid'] in ids}
    draft['state']['sources']=[s for s in draft['state']['sources'] if s['source_uid'] in used]
    edited['sources']=copy.deepcopy(draft['state']['sources'])
    target.parent.mkdir(parents=True,exist_ok=False)
    try:
        # Individually selected files belong to the old staging area. Make the new
        # project independent before a later clear can remove those files.
        for folder in (draft.get('catalog') or {}).get('staged_roots',[]):
            if not any(x['root_path']==folder for x in draft['state']['sources']):
                draft['state']['sources'].append(dict(source_uid=new_uid(),name='ZIP',root_path=folder))
        for item in list(draft['state']['sources']):
            raw=Path(item['root_path'])
            if raw.resolve().parent!=(source_dir/'selected_files').resolve():continue
            uuid.UUID(raw.name)
            dest=target.parent/'selected_files'/raw.name
            if not dest.exists():shutil.copytree(raw,dest)
            def relocate(value):
                if isinstance(value,dict):return {k:relocate(v) for k,v in value.items()}
                if isinstance(value,list):return [relocate(v) for v in value]
                if isinstance(value,str):return value.replace(str(raw),str(dest)).replace(raw.as_posix(),dest.as_posix())
                return value
            draft=relocate(draft)
            edited=relocate(edited)
        for state in (draft['state'],edited):
            state['project']=copy.deepcopy(seed['project'])
        db=open_db(target)
        try:
            with db:project_layers.insert_state(db,storage_dumps(seed,ensure_ascii=False))
            read(db,seed)
            write(db,draft,0)
            saved=dispatch_preparation(db,dict(action='preparation_save',state=edited,preparation_revision=1))
            if query.get('copy_assets'):
                from unified_scan import materialize
                materialize(saved['state'],target.parent)
                saved=write(db,saved,saved['revision'])
            result=dispatch_preparation(db,dict(action='preparation_merge',revision=0,preparation_revision=saved['revision'],keep_position=query.get('keep_position',True)))
            with db:project_layers.discard_preparation(db)
            return dict(name=name,merged=result['merged'])
        finally:db.close()
    except Exception:
        # Only the fresh UUID directory created above belongs to this operation.
        shutil.rmtree(target.parent)
        raise
