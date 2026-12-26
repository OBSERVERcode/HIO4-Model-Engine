"""UTF-8 JSON IPC for the WPF client. Reuses the authoritative Python core.

One request per process; stdout is reserved for the response. No shell commands.
"""
from __future__ import annotations
import project_layers
import preview_index
import contextlib
import os
import copy
import io
import json
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
# The bundled Windows interpreter also lists its installation's kernel in _pth.
# Keep the modules for the selected bridge together for staging and relocated apps.
sys.path.insert(0, str(ROOT))

from hio4_core import (open_db, load, initialize, save, calculate_numbers, validate,
                       record_build, undo, history_heads, soft_delete_model, reorder_family)
import hashlib
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
from hio4_exchange import export_xlsx, preview_import, import_xlsx
from hio4_game import country_names, scan_equipment, country_flags
from hio4_symbols import model_labels
from hio4_physical import import_physical
from hio4_routes import resolve_route

def snapshot(db):
    indexed = os.environ.get('HIO4_PREVIEW_INDEX') == '1'
    version = preview_index.stamp(db) if indexed else None
    state = load(db)
    root = state['project'].get('game_root', '')
    names = country_names(Path(root), 'simp_chinese', 'base') if root and Path(root).is_dir() else {}
    from hio4_defaults import preview
    defaults=preview(state)
    from owned_assets import namespace
    try:
        asset_prefix=namespace(state['project'])
    except (ValueError,KeyError):
        asset_prefix=None  # Old projects must still open to edit their prefixes.
    return {**({'_preview':preview_index.project_index(db,state,version)} if indexed else {}),
            'asset_prefix':asset_prefix,'history':history_heads(db),'chassis_preview':defaults,'visual_preview':{}, 'state': state, 'numbers': calculate_numbers(state), 'errors': validate(state),
            'country_names': names, 'model_labels': model_labels(state, calculate_numbers(state)),
            'country_flags': country_flags(Path(root), {c.get('game_tag') for c in state['countries'] if c.get('game_tag')}) if root and Path(root).is_dir() else {},
            'builds': [dict(zip(('build_uid','revision','created_at'), r)) for r in db.execute(
                'SELECT build_uid,revision,created_at FROM builds ORDER BY rowid DESC LIMIT 100')]}

def dispatch(q):
    # These two actions are private to server/index.mjs. Their paths are
    # already expanded by the authoritative load, never supplied by the UI.
    if q['action']=='indexed_model':
        from hio4_mesh_preview import preview_recipe
        from hio4_portable import require_utt_assets
        require_utt_assets(q['context'])
        return preview_recipe(q['recipe'],q.get('override'),material_details=q.get('material_details') is True)
    if q['action']=='indexed_icon':
        return preview_index.preparation_icon(q['recipe'],q['card'],q.get('package'))
    from hio4_portable import transform
    q = transform(q)
    action = q['action']
    if action=='document_source':
        from project_library import resolve_source
        data=Path(os.environ['HIO4_MANAGER_DATA'])
        base,path=resolve_source(data,set(q['excluded']),q['key'])
        return str(path) if base==data and path.is_relative_to(data/'project_files') else None
    if action=='document_stage':
        from project_library import stage_document
        return stage_document(Path(q['source']),Path(q['db']))
    if action in ('knowledge_library','knowledge_export'):
        from reality_knowledge import knowledge_library
        library=knowledge_library(os.environ.get('HIO4_MANAGER_DATA'))
        if action=='knowledge_export':
            import base64
            from hio4_exchange import knowledge_workbook
            book=knowledge_workbook(library['designations'])
            return dict(library=library,xlsx=base64.b64encode(book).decode('ascii'))
        return library
    if action in ('project_library','from_project','open_library'):
        from project_library import listing,create,open_snapshot
        data=Path(os.environ['HIO4_MANAGER_DATA'])
        excluded=set(q['excluded'])
        if action=='project_library':return listing(data,excluded,templates=True)
        if action=='from_project':return create(data,excluded,q['key'],q['name'],Path(q['db']))
        open_snapshot(data,excluded,q['key'],Path(q['db']))
        action='open_copy'
    if action == 'asset_game_library':
        from hio4_game_library import library_query
        return library_query(q)
    if action in ('asset_scan', 'asset_detail', 'asset_export'):
        from hio4_asset_resources import asset_action
        return asset_action(q)
    if action == 'source_catalog':
        from hio4_source_catalog import catalog_source
        return catalog_source(q)
    if action == 'source_native_pools':
        from native_pools import query
        return query(q)
    if action == 'source_variants':
        from variant_sources import query
        return query(q)
    if action == 'source_resolve':
        from hio4_source_graph import resolve_sources
        return resolve_sources(q['source_path'], q.get('dependency_roots', []), q['entries'])
    if action == 'source_scan':
        if q.get('entries'):
            from hio4_source_graph import resolve_sources
            return resolve_sources(q['source_path'], q.get('dependency_roots', []), q['entries'])
        from hio4_source_scan import scan_source
        return scan_source(q['source_path'], q.get('dependency_roots', []))
    path = Path(q['db']).resolve()
    if action=='joint_export':
        from joint_export import dispatch as review
        return review(Path(os.environ['HIO4_MANAGER_DATA']),path,q)
    if action in ('backup_list','backup_restore'):
        from project_recovery import snapshots
        root=Path(os.environ['HIO4_MANAGER_DATA'])
        if action=='backup_list':return snapshots(root,path)
        target=Path(q['target'])
        snapshots(root,path,target,q.get('token'))
        path=target
        action='open_copy'
    if action in ('find_kr','find_rt56','find_tech60'):
        from hio4_portable import workshop_root
        return {'path':workshop_root(action[5:])}
    if action=='find_utt':
        from hio4_portable import utt_root
        return {'path':utt_root()}
    if action=='seed_utt':
        # The server supplies a fresh path. Never write into a pre-existing project.
        sample=Path(__file__).resolve().parents[1]/'samples/utt.json'
        payload=sample.read_text('utf8')
        seed=json.loads(payload)
        if not seed.get('models') or seed['project'].get('utt_assignment_version')!=2:
            raise ValueError('Invalid UTT sample')
        path.parent.mkdir(parents=True,exist_ok=True)
        path.touch(exist_ok=False)
        db=open_db(path)
        try:
            with db:project_layers.insert_state(db,payload)
            return {'created':True}
        finally:db.close()
    if action != 'init' and not path.is_file():
        raise ValueError('项目不存在，请先新建或打开项目')
    db = open_db(path)
    try:
        if action=='local_mod':
            from local_mod import manage
            from prepare_tests import output_folder
            data=Path(os.environ.get('HIO4_MANAGER_DATA') or ROOT.parent/'data')
            uid,revision=db.execute("SELECT json_extract(payload,'$.project.project_uid'),json_extract(payload,'$.project.revision') FROM state WHERE id=1").fetchone()
            if revision!=q.get('revision'):raise ValueError('项目修订已变化，请刷新后重新操作')
            import sqlite3
            import export_history
            project=dict(project_uid=uid)
            base=output_folder(path,data/'exports')
            warnings=[]
            if q.get('operation') in ('restore','lock','unlock'):
                status=manage(project,base,data,{})
                warnings=export_history.update(load(db),data,status,q)
                status=manage(project,base,data,{})
            else:
                status=manage(project,base,data,q)
            if status['path']:
                try:status['history']=export_history.summary(data,status)
                except (OSError,ValueError,sqlite3.Error) as e:
                    warnings.append('读取导出历史失败 '+str(e))
            status['warnings']=warnings
            return status
        if action == 'batch_empty':
            # Only unvisited, unsaved import tabs are queried. A scan or save writes a row.
            return not (db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='preparation'").fetchone()
                        and db.execute('SELECT 1 FROM preparation WHERE id=1').fetchone())
        if action == 'open_copy':
            from hio4_portable import storage_dumps,storage_loads
            if db.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('项目数据库校验失败')
            raw=db.execute('SELECT payload FROM state WHERE id=1').fetchone()
            if not raw:raise ValueError('缺少项目数据')
            state=project_layers.read(db,'state',raw[0])
            state['project']['output_dir']=str(path.parent/'published')
            if q['action']=='backup_restore':
                state['project'].pop('maintenance_output_dir',None)
                state['project']['recovery_copy']=True
            with db:
                payload=storage_dumps(state,ensure_ascii=False)
                db.execute('UPDATE state SET payload=? WHERE id=1',(payload,))
                project_layers.publish(db,'state',payload)
            return snapshot(db)
        if action == 'desktop_copy':
            # Use SQLite backup so the snapshot also contains committed WAL pages.
            import sqlite3
            target=Path(q['target'])
            target.touch(exist_ok=False)
            with contextlib.closing(sqlite3.connect(target)) as dest:
                db.backup(dest)
                dest.execute('PRAGMA journal_mode=DELETE')
                update=q.get('changes') or {}
                if update:
                    current=load(dest)
                    if update.get('revision')!=current['project']['revision']:
                        raise ValueError('项目修订已变化，请刷新后重试')
                    if update.get('state'):
                        if update['state']['project']['project_uid']!=current['project']['project_uid']:
                            raise ValueError('项目身份不匹配')
                        save(dest,update['state'],'save_as',update['revision'])
                    if update.get('batch'):
                        from hio4_preparation import dispatch_preparation
                        dispatch_preparation(dest,dict(action='preparation_save',state=update['batch']['state'],
                            preparation_revision=update['batch']['preparation_revision']))
                if dest.execute('PRAGMA quick_check').fetchone()!=('ok',):
                    raise ValueError('SQLite 校验失败')
            return True
        if action=='discard_changes':
            from hio4_core import discard_changes
            restored=discard_changes(db,q.get('revision'),q.get('checkpoint'))
            return dict(name=restored['project']['name'],revision=restored['project']['revision'])
        if action == 'check_saved':
            if db.execute('PRAGMA quick_check').fetchone()!=('ok',):
                raise ValueError('SQLite 校验失败')
            project=load(db)['project']
            revision=project['revision']
            if q.get('revision',revision)!=revision:raise ValueError('项目修订已变化，请刷新后重试')
            return dict(revision=revision,name=project['name'])
        if action=='batch_stage':
            from batch_import import import_models
            return import_models(db,q)
        if action=='batch_complete':
            from batch_import import complete
            return complete(db,q)
        if action=='batch_import':
            from batch_import import import_models
            report=import_models(db,q)
            return dict(snapshot=snapshot(db),report=report)
        if action=='transfer_preparation':
            from project_transfer import transfer
            return transfer(db,q)
        if action=='preview_index':
            version=preview_index.stamp(db)
            return preview_index.project_index(db,load(db),version)
        if action=='preview_draft':
            from hio4_preparation import read
            version=preview_index.stamp(db)
            return preview_index.draft_index(read(db,load(db)),version)
        if action=='preparation_icon':
            from hio4_preparation import read
            draft=read(db,load(db))
            model=next(m for m in draft['state']['models'] if m['model_uid']==q['uid'])
            inv=model['source_inventory']
            card=draft['catalog']['icon_choices'][q['choice']] if q.get('choice') else inv.get('plugin_card') or inv['relation']
            recipe=model['source_recipe']
            rel=card['icon_path']
            package=(draft['catalog'].get('icon_choices') or {}).get(rel,{}).get('package')
            return preview_index.preparation_icon(recipe,card,package)
        if action in ('from_preparation','new_batch'):
            from project_from_preparation import create
            return create(db, q)
        if action == 'model_preview':
            if q.get('scene') is not None:
                from import_views import preview
                return preview(load(db),q['scene'])
            if str(q.get('model_uid','')).startswith('@host:'):
                from host_art import host_model
                return host_model(load(db)['project'],q['model_uid'])
            from hio4_mesh_preview import preview_model
            return preview_model(db,q)
        if action.startswith('preparation_'):
            from hio4_preparation import dispatch_preparation
            if action=='preparation_load' and os.environ.get('HIO4_PREVIEW_INDEX')=='1':
                version=preview_index.stamp(db)
                draft=dispatch_preparation(db,q)
                return {**draft,'_draftPreview':preview_index.draft_index(draft,version)}
            if action=='preparation_scan':
                from unified_scan import mount_sources
                q=mount_sources(db,q)
                try:return dispatch_preparation(db,q)
                except Exception:
                    import shutil
                    for folder in q['staged_roots']:shutil.rmtree(folder,ignore_errors=True)
                    raise
            return dispatch_preparation(db,q)
        if action == 'init':
            initialize(db, q['name'], str(path.parent / (path.stem + '_published')),host_kind=q.get('host_kind','vanilla'),host_path=q.get('host_path',''))
        if action in ('init', 'load'):
            return snapshot(db)
        s = load(db)
        if action not in ('export', 'scan', 'route_inspect', 'route_discover', 'host_preview', 'host_review') and q.get('revision') != s['project']['revision']:
            raise ValueError('项目修订已变化，请刷新后重新操作')
        if action=='finish_icon_import':
            from rendered_icons import finish_import
            finish_import(db,s,q)
            return snapshot(db)
        if action=='export_effects':
            from export_effects import preview
            return preview(s,q)
        if action=='export_presets':
            from export_presets import manage
            return manage(s['project'],q,Path(os.environ['HIO4_MANAGER_DATA']))
        if action=='project_resources':
            from project_resources import inspect
            return inspect(s)
        if action=='host_switch_preview':
            from hio4_bindings import switch_preview
            return switch_preview(db,s,q['options'])
        if action=='match_utt_icons':
            from hio4_utt_icon_match import trace,fill,bind_game_ships
            from hio4_portable import valid_utt
            options=s['project'].get('model_import') or {}
            root=options.get('host_path')
            if options.get('host_kind')!='utt' or not valid_utt(root) or s['project'].get('utt_assignment_version')!=2:
                raise ValueError('请在选择 Mod 中连接 UTT 3.0 目录')
            report=trace(s,root)
            count=fill(s,root,report)+bind_game_ships(s,s['project'].get('game_root'))
            if count:save(db,s,'UTT 原科技和生产图标匹配',q['revision'])
            return dict(project=snapshot(db),added=count)
        if action in ('interface_source','interface_pools'):
            from field_tree import view,pools
            return (view if action=='interface_source' else pools)(s['project'],q)
        if action=='interface_host_art':
            from host_art import preview
            return preview(s['project'],q,s)
        if action=='sharing_options':
            from sharing_options import options
            return options(s)
        if action=='interface_catalog':
            from interface_config import ui_catalog
            return ui_catalog(s)
        if action=='tier_tree':
            from tier_inheritance import route_choices
            return route_choices(s['project'])
        if action=='saved_models':
            from saved_merge import merge
            from project_library import listing,token
            root=Path(os.environ['HIO4_MANAGER_DATA'])
            if q.get('list'):
                rows=listing(root,set(q['excluded']))
                current=token(root,Path(q['db']))
                rows['items']=[r for r in rows['items'] if r['key']!=current]
                return rows
            result=merge(db,s,q,root,q['excluded'])
            if q.get('commit') and result['added']:result['snapshot']=snapshot(db)
            return result
        if action=='model_tech_choices':
            from hio4_tier_plan import editor_choices
            return editor_choices(s,q['model'])
        if action in ('host_preview', 'host_review'):
            from hio4_model_import import host_preview
            return host_preview(s['project'], q.get('options', s['project'].get('model_import')),
                                q.get('route', {}), q.get('service_year', 1990), review=action == 'host_review')
        if action == 'route_inspect':
            from hio4_routes import inspect_route
            return inspect_route(q['route'])
        if action in ('route_resolve', 'route_discover'):
            from hio4_routes import verify_position
            from hio4_preparation import route_source_roots
            route = q['route']
            roots = route_source_roots(db) if not route.get('official_catalog_key') else []
            return resolve_route(verify_position(route, s, roots))
        if action == 'delete_preview':
            from hio4_delete import cascade
            return cascade(s,q['scope'])
        if action == 'reorder_preview':
            draft = copy.deepcopy(s)
            family = next(f for f in draft['families'] if f['family_uid'] == q['uid'])
            group = [f for f in draft['families'] if all(f[k] == family[k] for k in ('country_uid', 'major_class', 'subrange'))]
            if family.get('sort_mode', 'auto') == 'auto':
                group.sort(key=lambda f: (f.get('sort_year_override') or f.get('first_service_year') or 10**9,
                                          f.get('same_year_order', 10**9), f.get('name_en', '').casefold(), f['family_uid']))
                for i, f in enumerate(group):
                    f['manual_order'] = i
            reorder_family(draft, q['uid'], q.get('before'))
            before, after = calculate_numbers(s), calculate_numbers(draft)
            return {'state': draft, 'changes': [{'uuid': k, 'before': before.get(k), 'after': after.get(k)}
                     for k in sorted(set(before) | set(after)) if before.get(k) != after.get(k)]}
        if action == 'preview':
            # Use the same ordering and deduplication rules as the actual edit.
            draft=save(db,q['state'],'web_model',q['revision'],preview=True)
            before,after=calculate_numbers(s),calculate_numbers(draft)
            moving={m['model_uid'] for m in q['state']['models'] if '_sourceChange' in m}
            overflow={f['family_uid'] for f in draft['families'] if f.get('origin_overflow')}
            return {'originOverflow':any(m['model_uid'] in moving and m['family_uid'] in overflow for m in draft['models']),
                    'changes':[{'uuid':k,'before':before.get(k),'after':after.get(k)}
                               for k in sorted(set(before)|set(after)) if before.get(k)!=after.get(k)]}
        if action == 'scene_inspect':
            if q.get('catalogue') or q.get('catalogue_files'):
                from import_views import catalogue
                return catalogue(q.get('catalogue',''),q.get('catalogue_files'))
            if q.get('convert'):
                from import_views import convert
                return convert(s,q['convert'])
            from scene_files import inspect
            return inspect(s,q)
        if action == 'scene_save':
            from physical_scene import save_scene
            report=save_scene(s,q,lambda:save(db,s,'scene_save',q['revision']))
            return dict(snapshot=snapshot(db),report=report)
        if action == 'scene_export':
            from physical_scene import export_scene
            return export_scene(s,q['model_uid'])
        if action == 'physical_import':
            staged=[]
            try:
                if (q.get('config') or {}).get('mode')=='entity':
                    from hio4_physical import link_entity
                    report=link_entity(s,db,q['config'],staged)
                else:
                    report = import_physical(s, q['paths'], Path(os.environ.get('HIO4_MANAGER_DATA') or ROOT.parent/'data')/'library', q.get('name',''), q.get('usage','base'), q.get('config'))
                save(db,s,'physical_import',q['revision'])
            except Exception:
                import shutil
                for path in staged:shutil.rmtree(path,ignore_errors=True)
                raise
            return {'snapshot': snapshot(db), 'report': report}
        if action == 'save':
            if q['state']['project']['project_uid'] != s['project']['project_uid']:
                raise ValueError('不能替换项目身份')

            save(db, q['state'], q.get('label', 'wpf_edit'), q['revision'])
        elif action == 'delete':
            soft_delete_model(s, q['uid'])
            save(db, s, 'wpf_soft_delete', q['revision'])
        elif action in ('undo','redo'):
            undo(db,q['revision'],redo=action=='redo')
        elif action == 'export':
            kind=q.get('kind','project')
            if kind not in ('project','routes','classification'):raise ValueError('Unknown report type')
            target = Path(q['path']) if q.get('path') else Path(s['project'].get('maintenance_output_dir') or path.parent / 'exports') / f'hio4-{kind}.xlsx'
            target = target.resolve()
            mod_dir = Path(s['project'].get('output_dir') or path.parent / 'published').resolve()
            if target.is_relative_to(mod_dir):
                raise ValueError('维护数据表目录不能放在 Mod 输出目录内')
            target.parent.mkdir(parents=True, exist_ok=True)
            if kind!='project':
                from hio4_exchange import export_report
                counts=export_report(s,target,kind,q.get('language','zh'))
                return {'path':str(target),'counts':counts}
            export_xlsx(s, target)
            return {'path': str(target)}
        elif action == 'import_preview':
            _, report = preview_import(s, Path(q['path']))
            return {'report': report, 'sha256': digest(Path(q['path']))}
        elif action == 'import':
            if digest(Path(q['path'])) != q['sha256']:
                raise ValueError('表格在预览后已变化，请重新预览')
            import_xlsx(db, Path(q['path']))
        elif action == 'scan':
            root = Path(s['project'].get('game_root') or '')
            if not (root / 'common/units/equipment').is_dir():
                raise ValueError('请在项目设置中指定游戏根目录')
            return {'rows': scan_equipment([root] + [Path(x['root_path']) for x in s['sources']
                   if x.get('kind') in ('mod', 'workshop') and x.get('root_path')])}
        elif action == 'icon_plan':
            from cross_export import export_cross
            options=q.get('mod')
            plan='artwork' if q.get('include_blueprints') is True else True
            from rendered_icons import use_icons
            with use_icons(None,q.get('icon_policy'),s['models']):
                if not options or options.get('scope')=='stage':
                    from plugin_export import export
                    return export(s,'USA' if options else q['country'],None,icon_plan=plan)
                if options['scope'] not in ('project','shared'):return dict(icons=[],blueprints=[]) if plan=='artwork' else []
                return export_cross(s,None,all_active=options['scope']=='project',preview_only=True,
                                    standalone=options['standalone'],options=options,icon_plan=plan)
        elif action == 'plugin_export':
            from plugin_export import export
            from designer_blueprints import use_blueprints
            country=q.get('country','USA')
            data=Path(os.environ.get('HIO4_MANAGER_DATA') or ROOT.parent/'data')
            from prepare_tests import output_folder
            from local_mod import remember
            folder=output_folder(path,data/'exports')
            if 'mod' in q:
                from mod_export import export_mod
                from rendered_icons import use_icons
                preview=q.get('preview_only') is True
                with use_icons({} if preview else q.get('generated_icons',{}),q.get('icon_policy'),s['models']), use_blueprints(None if preview else q.get('generated_blueprints',{})):
                    result=export_mod(s,folder,q['mod'],preview,history_data=data)
                try:remember(data,s['project'],result)
                except OSError as error:
                    result.setdefault('warnings',[]).append('无法记录最近导出目录 '+str(error))
                return result
            if q.get('cross') is True:
                from cross_export import export_cross
                return export_cross(s,folder,standalone=q.get('standalone') is True,all_active=q.get("all_active") is True,
                                    preview_only=q.get('preview_only') is True)
            from rendered_icons import use_icons
            with use_icons(q.get('generated_icons',{}),q.get('icon_policy'),s['models']), use_blueprints(q.get('generated_blueprints',{})):
                if q.get('utt') is True:
                    from plugin_export import export_utt
                    return export_utt(s,country,folder,workshop=q.get('workshop') is True)
                return export(s,country,folder)
        else:
            raise ValueError('未知操作：' + action)
        return snapshot(db)
    finally:
        db.close()

def main():
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        request = json.load(sys.stdin)
        with contextlib.redirect_stdout(io.StringIO()):
            result = dispatch(request)
        response = {'ok': True, 'result': result}
    except Exception as e:
        response = {'ok': False, 'error': str(e), 'type': type(e).__name__}
    print(json.dumps(response, ensure_ascii=False))

if __name__ == '__main__':
    main()
