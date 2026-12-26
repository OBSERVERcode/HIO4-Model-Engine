"""Managed physical asset import; preserves game paths and records unresolved links."""
import hashlib
import re
import shutil
from pathlib import Path
from hio4_core import new_uid

KINDS={'.mesh':'mesh','.obj':'preview_mesh','.glb':'preview_mesh','.gltf':'preview_mesh','.dds':'texture','.png':'image','.jpg':'image','.jpeg':'image','.tga':'texture','.anim':'animation','.asset':'entity','.gfx':'mesh_definition','.mtl':'material','.bin':'preview_buffer'}

def assembly_inventory(model,entity):
    # Research/production and localization evidence belongs to the catalog entry.
    old=model.get('source_inventory') or {}
    links={k:old[k] for k in ('special_projects','memberships','original_routes','relation','plugin_card') if k in old}
    return dict(links,status='resolved',entity=entity,issues=[])


def _prune_unreferenced(state, appearance_uid=None, source_uid=None):
    """Retire replaced records while keeping library files for undo history."""
    if appearance_uid and not any(m.get('appearance_uid')==appearance_uid for m in state['models']) and not any(a.get('inherits_uid')==appearance_uid for a in state['appearances']):
        state['appearances'][:]=[a for a in state['appearances'] if a['appearance_uid']!=appearance_uid]
    if source_uid and not any(a.get('source_uid')==source_uid for a in state['appearances']) and not any(i.get('source_uid')==source_uid for i in state['icons']) and not any(m.get('source_uid')==source_uid for m in state['models']):
        state['sources'][:]=[s for s in state['sources'] if s['source_uid']!=source_uid]
        state['resources'][:]=[r for r in state['resources'] if r['source_uid']!=source_uid]

def link_entity(state, db, config, staged):
    """Replace only the selected model's physical binding. Other models may share this entity."""
    from hio4_preparation import prepare_source, source_index_path
    from hio4_source_graph import SourceGraph
    from unified_scan import mount_sources

    model=next((m for m in state['models'] if m['model_uid']==config.get('model_uid') and not m.get('deleted')),None)
    if not model:raise ValueError('关联型号不存在，请先保存型号')
    entity=config.get('entity')
    if not isinstance(entity,str) or not entity.strip() or config.get('game_entity',entity)!=entity:
        raise ValueError('请选择一个型号')
    query=mount_sources(db,config)
    staged.extend(query['staged_roots'])
    query,root,_,issues=prepare_source(db,query,state['project'].get('game_root'),dict(staged=staged))
    graph=SourceGraph(str(root),query['dependency_roots'],index_path=source_index_path())
    resolved=graph.resolve(dict(entity=entity),reference_only=True)
    if resolved['status']!='resolved':
        raise ValueError(entity+' · '+' · '.join(resolved['unresolved']))
    recipe=dict(source_path=str(root),dependency_roots=query['dependency_roots'],entity=entity)
    binding=dict(source_entity=entity,source_recipe=recipe)
    old_app,old_source=model.get('appearance_uid'),model.get('source_uid')
    source,appearance=new_uid(),new_uid()
    state['sources'].append(dict(source_uid=source,name=root.name,root_path=str(root)))
    state['appearances'].append(dict(appearance_uid=appearance,source_uid=source,name=entity,
                                     source_entity=entity,model_binding=binding))
    for key in ('source_mesh','source_mesh_override','reuse_model_uid','import_origin'):
        model.pop(key,None)
    model.update(appearance_uid=appearance,source_uid=source,source_inventory=assembly_inventory(model,entity),**binding)
    _prune_unreferenced(state,old_app,old_source)
    return dict(mode='entity',files=len(resolved['files']),warnings=[str(issue) for issue in issues])

def _import_files(state, paths, library, name, usage='base', discover=True):
    from hio4_resource_metadata import discover_companions
    paths=discover_companions(paths) if discover else list(paths)
    files=[]
    for raw in paths:
        path=Path(raw).resolve()
        if not path.exists(): raise ValueError(f'文件不存在: {path}')
        candidates=path.rglob('*') if path.is_dir() else [path]
        for file in candidates:
            if file.is_file() and file.suffix.lower() in KINDS:
                files.append(file.resolve())
                if len(files)>5000: raise ValueError('单次导入超过 5000 个文件，请缩小目录范围')
    files=list(dict.fromkeys(files))
    if not files: raise ValueError('未找到支持的模型、材质、贴图、动画或实体声明')
    if sum(f.stat().st_size for f in files)>1024**3: raise ValueError('单次导入超过 1 GB，请拆分来源')
    from hio4_game_library import installed_root
    native = installed_root(state['project'].get('game_root'), files[0]) if usage=='icon' and len(files)==1 else None
    source_uid=new_uid()
    dest=native or Path(library)/source_uid
    if not native:
        dest.mkdir(parents=True)
    source={'source_uid':source_uid,'name':name or files[0].stem,'root_path':str(dest),'kind':'installed' if native else 'physical','usage':usage}
    rows=[];seen={}
    for file in files:
        gfx_parent=next((p.parent for p in file.parents if p.name.lower()=='gfx'),None)
        if file.suffix.lower() in ('.asset','.gfx'):
            relative=f'gfx/entities/{source_uid}_{file.name}'
        elif gfx_parent:
            relative=file.relative_to(gfx_parent).as_posix()
        elif file.suffix.lower() in ('.asset','.gfx'):
            relative=f'gfx/entities/imported/{source_uid}/{file.name}'
        elif usage=='icon':
            relative=f'gfx/interface/imported/{source_uid}/{file.name}'
        else:
            relative=f'gfx/models/units/imported/{source_uid}/{file.name}'
        if usage=='icon' and not native and len(files)==1 and file.suffix.lower()=='.dds':
            if not re.fullmatch(r'gfx/[A-Za-z0-9_./-]+\.dds',relative) or '..' in relative:
                relative=f'gfx/interface/imported/{source_uid}/icon.dds'
        sha=hashlib.sha256(file.read_bytes()).hexdigest()
        if relative in seen and seen[relative]!=sha: raise ValueError(f'同路径内容冲突: {relative}')
        seen[relative]=sha
        if not native:
            target=dest/relative
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(file,target)
        rows.append({'resource_uid':new_uid(),'source_uid':source_uid,'relative_path':relative,'file_type':KINDS[file.suffix.lower()], 'sha256':sha,'size':file.stat().st_size,'original_path':str(file),'usage':usage})
    state['sources'].append(source);state['resources'].extend(rows)
    appearance={'appearance_uid':new_uid(),'source_uid':source_uid,'name':source['name'],'resource_uids':[r['resource_uid'] for r in rows], 'preview_resource_uid':next((r['resource_uid'] for r in rows if Path(r['relative_path']).suffix.lower() in ('.glb','.obj')),None),'icon_resource_uid':next((r['resource_uid'] for r in rows if r['file_type']=='image' or (usage=='icon' and Path(r['relative_path']).suffix.lower()=='.dds')),None)}
    state['appearances'].append(appearance)
    warnings=[]
    if any(not any(p.name.lower()=='gfx' for p in f.parents) for f in files): warnings.append('部分文件没有原游戏虚拟路径；已放入规范目录，声明内的引用路径仍需核对和绑定。')

    if usage=='attachment': warnings.append('外挂资源已登记；挂点、变换、动画继承仍须配置，当前适配器不支持任意外挂自动生成。')
    if any(r['file_type'].startswith('preview') for r in rows): warnings.append('OBJ/GLB/GLTF 仅用于预览，不能直接作为游戏 PDX mesh 输出。')
    source['import_warnings']=warnings
    return {'source_uid':source_uid,'appearance_uid':appearance['appearance_uid'],'files':len(rows),'warnings':warnings}


def import_physical(state, paths, library, name, usage='base', config=None):
    """Persist resource recipes without claiming unsupported overrides are compiled."""
    from copy import deepcopy
    config = deepcopy(config or {})
    mode = config.get('mode', 'base')
    if mode not in ('base','reuse','retexture','attachment','animated','icon'):
        raise ValueError('未知资源组合方式')
    base = next((a for a in state['appearances'] if a['appearance_uid']==config.get('base_appearance_uid')), None)
    if mode in ('reuse','retexture','attachment') and not base:
        raise ValueError('请选择要复用的已有外观')
    slots=config.get('files', {})
    if mode=='retexture' and (not config.get('material_slot') or not any(slots.get(k) for k in ('diffuse','normal','specular'))):
        raise ValueError('换贴图需要材质槽名称和至少一张覆盖贴图')
    if mode=='attachment' and (not config.get('locator') or not slots.get('attachment')):
        raise ValueError('挂件需要附件文件和主体挂点 locator')
    if mode=='icon' and (not config.get('game_tag') or not config.get('archetype') or not slots.get('icon')):
        raise ValueError('图标需要游戏国家、装备族和图标文件')
    if mode=='icon':
        from hio4_chassis_icons import icon_modes
        add_to_pool, set_default = icon_modes(config)
        derived=config.get('derived_key','') if config.get('derived_icon') else ''
        if config.get('derived_icon') and not re.fullmatch('[A-Za-z0-9_]{1,150}',derived):
            raise ValueError('请填写唯一的派生设计键')
    icon_family=None
    if mode=='icon' and config.get('model_uid'):
        model=next((m for m in state['models'] if m['model_uid']==config['model_uid'] and not m.get('deleted')),None)
        if not model:
            raise ValueError('关联型号不存在，请先保存型号')
        if not any(m.get('family_uid')==model['family_uid'] and m.get('is_base') and not m.get('deleted') for m in state['models']):
            raise ValueError('图标关联的家族缺少基础型号')
        icon_family=next((f for f in state['families'] if f['family_uid']==model['family_uid'] and not f.get('deleted')),None)
        if not icon_family:
            raise ValueError('图标关联的基础型号家族不存在')
    year_text=str(icon_family.get('first_service_year') if icon_family else config.get('first_service_year') or '').strip() if mode=='icon' else ''
    if mode=='icon' and (not year_text.isdecimal() or not 1 <= int(year_text) <= 9999):
        raise ValueError('图标需要有效的服役起始年份（1–9999）')
    binding={k:config[k] for k in ('author','origin_mod','source_entity','legacy_source_id','legacy_source_stem') if k in config}
    binding['resource_notes']=config.get('notes','')
    if mode=='reuse':
        appearance=deepcopy(base)
        appearance['appearance_uid']=new_uid()
        appearance['name']=name or base.get('name','复用外观')
        state['appearances'].append(appearance)
        report={'source_uid':base.get('source_uid'),'appearance_uid':appearance['appearance_uid'],'files':0,'warnings':[]}
        binding={**base.get('model_binding',{}),**{k:v for k,v in binding.items() if v}}
    else:
        report=_import_files(state,paths,library,name,'icon' if mode=='icon' else usage,discover=mode!='icon' and config.get('source_mode')!='files')
        appearance=state['appearances'][-1]
        source=state['sources'][-1]
        source.update(author=config.get('author',''),origin_mod=config.get('origin_mod',''),notes=config.get('notes',''))
        rows=[r for r in state['resources'] if r['source_uid']==source['source_uid']]
        resources={k:next((r['resource_uid'] for r in rows if Path(r['original_path'])==Path(v).resolve()),None) for k,v in slots.items() if v}
        appearance['file_slots']=resources
        if slots.get('mesh'):
            binding['source_mesh']=next((r['relative_path'] for r in rows if r['resource_uid']==resources.get('mesh')),'')
        if mode in ('retexture','attachment'):
            appearance['inherits_uid']=base['appearance_uid']
            if mode=='retexture':
                appearance['texture_overrides']={k:resources[k] for k in ('diffuse','normal','specular') if resources.get(k)}
                report['warnings'].append('贴图覆盖配置已保存；通用覆盖生成器尚未接入，不能直接生成 Mod。')
            else:
                attachment={'binding_uid':new_uid(),'appearance_uid':appearance['appearance_uid'],'resource_uid':resources.get('attachment'),'locator':config['locator'],'notes':config.get('attachment_notes','')}
                state['attachments'].append(attachment)
                appearance['attachment_uids']=[attachment['binding_uid']]
        if mode=='icon':
            icon_resource=next((r for r in rows if r['resource_uid']==resources.get('icon')),None)
            if not icon_resource or Path(icon_resource['relative_path']).suffix.lower()!='.dds':
                raise ValueError('装备设计器图标需要 DDS 文件')
            year=int(year_text)
            icon_data={'source_uid':source['source_uid'],
                'resource_uid':icon_resource['resource_uid'],'relative_path':icon_resource['relative_path'],
                'game_tag':config['game_tag'].strip().upper(),'archetype':config['archetype'].strip(),
                'model_uid':config.get('model_uid'),
                'family_uid':icon_family['family_uid'] if icon_family else None,
                'first_service_year':year,'weight':year,'enabled':True,'auto_binding':False,
                'add_to_pool':add_to_pool,'default_for_chassis':set_default,
                'prefer_pool_icon':bool(config.get('prefer_pool_icon',False)),
                'technology_icon':bool(config.get('technology_icon')),
                'derived_icon':bool(config.get('derived_icon')),'derived_key':derived}
            prior=next((i for i in state['icons'] if i['icon_uid']==config.get('icon_uid')),None)
            if prior:
                if prior.get('model_uid') not in (None,config.get('model_uid')):
                    raise ValueError('不能修改其他型号的图标')
                old_source_uid=prior.get('source_uid')
                prior.update(icon_data)
                old_appearance=next((a for a in state['appearances'] if a.get('source_uid')==old_source_uid),None)
                _prune_unreferenced(state,old_appearance.get('appearance_uid') if old_appearance else None,old_source_uid)
            else:
                state['icons'].append({'icon_uid':new_uid(),**icon_data})
            report['warnings'].append('构建时按目标宿主和服役年份解析图标的具体装备。')
        if mode in ('base','animated'):
            from hio4_resource_metadata import infer_metadata
            report['warnings'].extend(infer_metadata(state,source,appearance,config,binding))
            source['import_warnings']=report['warnings']
    appearance['recipe']=config
    appearance['model_binding']=binding
    if mode!='icon' and config.get('model_uid'):
        model=next((m for m in state['models'] if m['model_uid']==config['model_uid'] and not m.get('deleted')),None)
        if not model:
            raise ValueError('关联型号不存在，请先保存型号')
        old_appearance_uid,old_source_uid=model.get('appearance_uid'),model.get('source_uid')
        if mode in ('base','animated','reuse') or (model.get('source_recipe') or {}).get('scene') or (binding.get('source_recipe') or {}).get('scene'):
            # A declaration replaces the previous visual source, including a scanned recipe.
            if mode in ('base','animated','reuse') and binding.get('source_entity'):
                binding.setdefault('source_inventory',assembly_inventory(model,binding['source_entity']))
            if (recipe:=binding.get('source_recipe')) and recipe.get('scene'):
                binding.update(source_entity=recipe['entity'],source_inventory=assembly_inventory(model,recipe['entity']))
            for key in ('source_recipe','source_entity','source_inventory','source_mesh','source_mesh_override','reuse_model_uid'):
                model.pop(key,None)
        model.update(source_uid=report['source_uid'],appearance_uid=report['appearance_uid'],**binding)
        if old_appearance_uid!=report['appearance_uid']:
            _prune_unreferenced(state,old_appearance_uid,old_source_uid)
    report['mode']=mode
    report['binding']=binding
    return report
