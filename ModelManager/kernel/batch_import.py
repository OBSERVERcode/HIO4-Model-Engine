"""Import a single model or review a project-local batch before committing."""
from pathlib import Path
from hashlib import sha256
import os
import shutil

from hio4_core import load
from hio4_preparation import dispatch_preparation, read, write, empty_draft
from unified_scan import mount_sources


def source_key(model):
    # A rescan should not undo a user's changes to names, countries or roles.
    inv=model.get('source_inventory') or {}
    recipe=model.get('source_recipe') or {}
    if not recipe.get('entity') or model.get('deleted') or model.get('source_mesh_override'):
        return None
    root=recipe.get('source_path')
    if not root:return None
    return (model.get('import_origin') or os.path.normcase(str(Path(root).resolve())),
            recipe['entity'],inv.get('model_key'))


def import_models(db, q):
    main=load(db)
    project=main['project']
    if project.get('project_kind')=='batch':raise ValueError('请在模型管理中导入')
    if q.get('project_uid')!=project['project_uid'] or q.get('revision')!=project['revision']:
        raise ValueError('项目修订已变化，请刷新后重试')
    staging=q.get('action')=='batch_stage'
    selected=q.get('staged_ids')
    if staging or selected is not None:
        pending=read(db,main)
        if pending['revision']!=q.get('preparation_revision'):
            raise ValueError('预备导入已变化，请刷新后重试')
    if staging and pending['state']['models']:
        raise ValueError('请先合并或清空当前预备区，再扫描下一批')
    if selected is not None:
        if staging or not isinstance(selected,list) or not selected or len(set(selected))!=len(selected):
            raise ValueError('请选择至少一个完整型号')
        ids=set(selected)
        draft=pending
        data=draft['state']
        data['models']=[m for m in data['models'] if m['model_uid'] in ids and not m.get('deleted')]
        if len(data['models'])!=len(ids):raise ValueError('预备导入已变化，请刷新后重试')
        direct=dict(staged=[],blocked=[],committed=False)
        origin=None
    else:
        files=q.get('source_files') or []
        path=q.get('source_path','')
        if not files and not path.strip():raise ValueError('请选择必要文件或来源目录')
        origin=None
        if files or Path(path).suffix.lower()=='.zip':
            # Staging folders change per run. Keep one short stable key even for long file lists.
            paths=sorted(os.path.normcase(str(Path(p).resolve())) for p in files or [path])
            origin=sha256('\n'.join(paths).encode('utf8')).hexdigest()
        query=mount_sources(db,dict(action='preparation_scan',preparation_revision=0,source_files=files,
            source_path='' if files else path,game_entity=q.get('game_entity'),batch_entities=q.get('batch_entities'),
            appearance_scope=q.get('appearance_scope','new'),
            dependency_roots=q.get('dependency_roots') or []))
        direct=dict(staged=query['staged_roots'],blocked=[],committed=False)
    try:
        if selected is None:draft=dispatch_preparation(db,query,direct=direct)
        data=draft['state']
        catalog=draft['catalog'] or {}
        existing={source_key(m) for m in main['models']}
        existing.discard(None)
        count=len(data['models'])
        if q.get('single') and count>1:
            raise ValueError('请选择一个型号，多个型号请使用批量导入')
        chosen=[]
        candidates=[]
        duplicates=0
        for model in data['models']:
            inv=model['source_inventory']
            if origin:model['import_origin']=origin
            key=source_key(model)
            if key in existing:
                duplicates+=1
                continue
            model['import_selected']=False
            candidates.append(model)
            if inv['status']!='resolved' or model.get('attach_import_mode') in ('pending','dependency','children'):
                issues=inv.get('unresolved') or inv.get('issues') or [inv['status']]
                direct['blocked'].append(dict(entity=model['source_entity'],reason=' · '.join(map(str,issues))))
                continue
            if key:existing.add(key)
            if not model.get('name_en','').strip():model['name_en']=model['source_entity']
            model['import_selected']=True
            chosen.append(model)
        if staging:
            if candidates:
                data['models']=candidates
                data['project']['batch_flags']=bool(q.get('flags',project.get('icon_flags')))
                write(db,draft,pending['revision'])
                direct['committed']=True
            return dict(scanned=count,staged=len(candidates),duplicates=duplicates,
                        excluded=(catalog.get('appearance_filter') or {}).get('excluded',0))
        saved=main
        if chosen:
            data['models']=chosen
            if selected is not None and q.get('copy_assets'):
                from unified_scan import materialize
                from hio4_core import new_uid
                # Each partial copy owns a different directory. Keep the original
                # source identity for deduplication across later scans.
                remap={src['source_uid']:new_uid() for src in data['sources']}
                for row in [*data['sources'],*data['appearances'],*chosen]:
                    if row.get('source_uid') in remap:row['source_uid']=remap[row['source_uid']]
                for m in chosen:
                    if not m.get('import_origin'):
                        m['import_origin']=os.path.normcase(str(Path(m['source_recipe']['source_path']).resolve()))
                folder=materialize(data,Path(db.execute('PRAGMA database_list').fetchone()[2]).parent)
                if folder:direct['staged'].append(folder)
            saved=dispatch_preparation(db,dict(action='preparation_merge',revision=q['revision'],
                keep_position=q.get('keep_position',True),preparation_revision=0),incoming=data,direct=direct)
        old={m['model_uid'] for m in main['models']}
        added=[m for m in saved['models'] if m['model_uid'] not in old and not m.get('deleted')]
        evidence={k:catalog[k] for k in ('entry_audit','physical_index','physical_summary','excluded_appearances') if k in catalog}
        return dict(catalog=evidence,added=len(added),scanned=count,duplicates=max(0,count-len(added)-len(direct['blocked'])),
                    grouped=catalog.get('duplicates',0),excluded=(catalog.get('appearance_filter') or {}).get('excluded',0),
                    blocked=direct['blocked'],dependencies=catalog.get('dependency_issues',[]),
                    unsigned=sum(not m.get('author','').strip() for m in added),
                    unclassified=sum(not m.get('reality_role') for m in added),
                    unmapped=sum(bool(m.get('reality_role')) and not m.get('route_uid') for m in added),
                    model_ids=[m['model_uid'] for m in added])
    finally:
        # ZIPs and selected files are owned by this operation. Undo/redo needs
        # their contents after a commit, even if the caller closes immediately.
        if not direct['committed']:
            for path in direct['staged']:shutil.rmtree(path,ignore_errors=True)


def complete(db,q):
    """Acknowledge only rows that really landed, after the icon transaction."""
    main=load(db)
    draft=read(db,main)
    if draft['revision']!=q.get('preparation_revision') or main['project']['project_uid']!=q.get('project_uid'):
        raise ValueError('预备导入已变化，请刷新后重试')
    live={m['model_uid'] for m in main['models'] if not m.get('deleted')}
    done=live.intersection(q['ids'])
    remaining=[m for m in draft['state']['models'] if m['model_uid'] not in done and not m.get('deleted')]
    if not remaining:draft=empty_draft(main)
    else:draft['state']['models']=remaining
    return write(db,draft,q['preparation_revision'])
