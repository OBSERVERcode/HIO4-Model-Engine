"""Read-only import drafts. The database and managed resource library are never written."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from hio4_mesh_preview import preview_recipe
from hio4_physical import import_physical
from hio4_source_graph import SourceGraph
from hio4_source_scan import scalar
from scene_files import inspect,from_model
from physical_scene import build


from contextlib import contextmanager,ExitStack

@contextmanager
def source(folder,files):
    # Use the same virtual paths as preparation. No library or project writes.
    if not files and Path(folder).is_dir():
        yield folder
        return
    from hio4_preview_graph import cache_enabled
    from hio4_asset_resources import mount_zip
    from hio4_preparation import stage_selected
    from zipfile import ZipFile
    with TemporaryDirectory(prefix='pro-source-') as tmp:
        target=Path(tmp)/'source'
        if files:
            if len(files)>5000 or sum(Path(f).stat().st_size for f in files)>1024**3:
                raise ValueError('预览上限为 5000 个文件、1 GB')
            stage_selected(files,target)
        elif Path(folder).is_absolute() and Path(folder).suffix.lower()=='.zip':
            with ZipFile(folder) as archive:
                if len(archive.infolist())>12000 or sum(z.file_size for z in archive.infolist())>1024**3:
                    raise ValueError('压缩包较大，请在预备区扫描')
            mount_zip(Path(folder),target)
        else:raise ValueError('请选择 Mod 目录、ZIP 或一组文件')
        previous=cache_enabled.set(False)
        try:yield str(target)
        finally:cache_enabled.reset(previous)


def catalogue(folder,files=None):
    with source(folder,files) as mounted:
        return entities(mounted)


def preview_entities(graph):
    """Fold manager-generated slot aliases only when this scan has their original."""
    aliases = {}
    for name in graph.primary_entities:
        if not name.startswith('H4M_'):
            continue
        records = graph.index['entity', name]
        if len(records) != 1:
            continue
        nodes = records[0]['node']['value']
        if len(nodes) == 2 and scalar(nodes, 'name') == name:
            parent = scalar(nodes, 'clone')
            if parent in graph.primary_entities:
                aliases[name] = parent

    # Only hide chains ending in a visible original. Leave cycles for diagnosis.
    visible = graph.primary_entities.difference(aliases)
    resolved = set()
    for name in aliases:
        chain = set()
        while name not in visible and name not in resolved and name not in chain:
            chain.add(name)
            name = aliases[name]
        if name in chain:
            visible.update(chain)
        else:
            resolved.update(chain)
    return sorted(visible, key=str.casefold)


def entities(folder):
    root=Path(folder)
    if not root.is_absolute() or not root.is_dir() or not ((root/'gfx').is_dir() or root.name.lower()=='gfx'):
        raise ValueError('请选择带 gfx 的 Mod 目录或 gfx 目录。散件请使用「整个文件夹」。')
    graph=SourceGraph(root,asset_mode=True)
    names=preview_entities(graph)
    return dict(entities=names,warnings=graph.errors[:3])


def dependencies(state,root):
    game=state['project'].get('game_root')
    return [game] if game and Path(game).is_dir() and Path(game).resolve()!=Path(root).resolve() else []


def appearance_scene(state,uid):
    a=next((a for a in state['appearances'] if a['appearance_uid']==uid),None)
    if not a:raise ValueError('请先选择已有外观')
    model=next((m for m in state['models'] if m.get('appearance_uid')==uid and not m.get('deleted')),None)
    binding=a.get('model_binding') or {}
    recipe=(model or {}).get('source_recipe') or binding.get('source_recipe')
    if recipe and recipe.get('scene'):return dict(scene=deepcopy(recipe['scene']),warnings=[])
    source=next((s for s in state['sources'] if s['source_uid']==a.get('source_uid')),None)
    if not recipe and source:
        root=Path(source['root_path'])
        entity=binding.get('source_entity') or a.get('source_entity') or (model or {}).get('source_entity')
        if entity:recipe=dict(entity=entity,source_path=str(root),dependency_roots=dependencies(state,root))
        else:
            files=[r for r in state['resources'] if r['source_uid']==a['source_uid'] and r['file_type']=='mesh']
            if len(files)==1:
                return inspect(state,dict(mesh=str(root/files[0]['relative_path'])))
    if not recipe:raise ValueError('该外观没有可确定的网格，请指定主体文件')
    return extract(state,recipe,(model or {}).get('source_mesh_override'))


def extract(state,recipe,override=None):
    view=dict(state,models=[dict(model_uid='draft',source_recipe=recipe,source_mesh_override=override)])
    return from_model(view,'draft')


def convert(state,config):
    """Convert single-mesh legacy overrides into editable scene data when unambiguous."""
    result=appearance_scene(state,config['base_appearance_uid'])
    scene=result.get('scene') or dict(parts=[result['part']])
    root=scene['parts'][0]
    files=config.get('files') or {}
    if config['mode']=='retexture':
        key=config['material_slot'].strip()
        matches=[r for r in root['materials'] if key in (r['name'],f"{r['name']}[{r['index']}]")]
        if len(matches)!=1:raise ValueError('材质槽不唯一，请填写对象名和序号，例如 '+root['materials'][0]['name']+'[0]')
        matches[0].update({k:files[k] for k in ('diffuse','normal','specular') if files.get(k)})
    elif config['mode']=='attachment':
        child=inspect(state,dict(mesh=files['attachment']))['part']
        key=config['locator'].strip()
        anchors=[k for k in root['anchors'] if key in (k,k.split('/',1)[1])]
        if len(anchors)!=1:raise ValueError('挂点不唯一或不存在，请在自由组合中指定挂点')
        child.update(role='extra',parent=0,anchor=anchors[0])
        scene['parts'].append(child)
    return dict(scene=scene,warnings=result.get('warnings',[]))


def preview(state,draft):
    if draft.get('kind')=='catalogue':
        with ExitStack() as stack:
            folder=stack.enter_context(source(draft['folder'],draft.get('files')))
            roots=dependencies(state,folder)
            for path in dict.fromkeys(draft.get('dependency_roots',[])):
                if path and path!=draft['folder'] and path not in roots:
                    roots.append(stack.enter_context(source(path,None)))
            return preview_recipe(dict(source_path=folder,entity=draft['entity'],dependency_roots=roots))
    if draft.get('kind')!='physical':return build(draft,preview=True)
    config=draft['config']
    mode=config['mode']
    if mode=='reuse':
        uid=config['base_appearance_uid']
        item=next((a for a in state['appearances'] if a['appearance_uid']==uid),{})
        model=next((m for m in state['models'] if m.get('appearance_uid')==uid and not m.get('deleted')),{})
        recipe=model.get('source_recipe') or (item.get('model_binding') or {}).get('source_recipe')
        if recipe and not recipe.get('scene'):return preview_recipe(recipe,model.get('source_mesh_override'))
    if mode in ('retexture','attachment','reuse'):
        return build(convert(state,config)['scene'],preview=True)
    if mode not in ('base','animated'):raise ValueError('未知导入方式')
    files=config.get('files',{})
    if files.get('mesh') and not config.get('declaration_files'):
        part=inspect(state,dict(mesh=files['mesh']))['part']
        if len(part['materials'])==1:
            part['materials'][0].update({k:files[k] for k in ('diffuse','normal','specular') if files.get(k)})
        return build(dict(parts=[part]),preview=True)
    # Resolve the actual staged declaration and alias, not the previous model on the card.
    with TemporaryDirectory(prefix='pro-declaration-') as tmp:
        config=dict(config,model_uid=None)
        scratch={**state,**{key:list(state[key]) for key in ('sources','appearances','resources')}}
        report=import_physical(scratch,draft['paths'],Path(tmp),'preview','base',config)
        entity=report['binding'].get('source_entity')
        if not entity:raise ValueError('未找到唯一实体，请在高级信息指定源 Entity 或改选单个网格')
        folder=str(Path(tmp)/report['source_uid'])
        from hio4_preview_graph import cache_enabled
        previous=cache_enabled.set(False)
        try:result=preview_recipe(dict(source_path=folder,dependency_roots=dependencies(state,folder),entity=entity))
        finally:cache_enabled.reset(previous)
        result['warnings'].extend(report['warnings'])
        return result
