"""Local mesh / folder intake. Never infer an attachment or bind an ambiguous file."""
from collections import defaultdict
from pathlib import Path
import os
import re
from hio4_mesh_preview import decode_mesh, read_pdx_tree
from hio4_source_graph import file_stamp
from hio4_asset_resources import mesh_images
from scene_transform import anchors

CHANNELS={'diffuse':'diff','normal':'n','specular':'spec'}
LABELS={'diffuse':'颜色','normal':'法线','specular':'高光'}


def local(raw,extensions):
    path=Path(raw)
    if not path.is_absolute() or not path.is_file() or path.resolve().suffix.lower() not in extensions:
        raise ValueError('请选择有效文件 '+', '.join(extensions)+' · '+str(path))
    path=path.resolve()
    size=path.stat().st_size
    if not 0<size<=64*1024**2:raise ValueError('文件为空或超过 64 MB '+path.name)
    with path.open('rb') as f:head=f.read(128)
    if path.suffix.lower()=='.dds' and (len(head)!=128 or head[:4]!=b'DDS ' or size<=128):
        raise ValueError('无效 DDS 文件 '+path.name)
    if path.suffix.lower()=='.tga' and (len(head)<18 or head[2] not in (1,2,3,9,10,11) or not all(int.from_bytes(head[i:i+2],'little') for i in (12,14))):
        raise ValueError('无效 TGA 文件 '+path.name)
    return path


def slots(path):
    images,_=mesh_images(*file_stamp(str(path)))
    raw={(slot,channel):filename for slot,channel,filename in images}
    result=[]
    for surface in decode_mesh(path):
        key=surface['name'],surface['index']
        result.append(dict(name=key[0],index=key[1],**{ch:raw.get((key,'texture_'+ch),'') for ch in CHANNELS}))
    return result


def joints(path):
    blocks=[n for n in read_pdx_tree(path,info_only=True)['children'] if n['name']=='info']
    if len(blocks)!=1 or not blocks[0]['children']:raise ValueError('动画缺少骨骼信息 '+path.name)
    return {j['name']:j['props'].get('t') for j in blocks[0]['children']}


def collect(folder,recursive):
    found=defaultdict(list)
    count=0
    for root,dirs,files in os.walk(folder):
        count+=len(files)+len(dirs)
        if count>10000:raise ValueError('目录过大，请只选择模型所在的文件夹')
        dirs[:]=[d for d in sorted(dirs) if not getattr(Path(root)/d,'is_junction',lambda:False)() and (Path(root)/d).resolve().is_relative_to(folder)] if recursive else []
        for name in sorted(files):
            if Path(name).suffix.lower() in ('.mesh','.dds','.tga','.anim'):
                path=(Path(root)/name).resolve()
                if path.is_relative_to(folder):found[name.casefold()].append(path)
    return found


def from_model(state,uid):
    from hio4_preview_graph import PreviewGraph
    from hio4_source_scan import scalar,fields
    from hio4_mesh_preview import preview_overrides
    model=next(m for m in state['models'] if m['model_uid']==uid and not m.get('deleted'))
    recipe=model.get('source_recipe') or {}
    if 'scene' in recipe:return dict(scene=recipe['scene'],warnings=[],meshes=[])
    if not recipe.get('source_path'):raise ValueError('当前型号没有可读取的实体来源')
    graph=PreviewGraph(recipe['source_path'],recipe.get('dependency_roots',[]))
    entity=graph.effective('entity',recipe['entity'])
    mesh=graph.effective('pdxmesh',model.get('source_mesh_override') or scalar(entity['nodes'],'pdxmesh'))
    info=graph.file(scalar(mesh['nodes'],'file'),mesh['relative'])
    path=Path(info['path'])
    objects=next(n for n in read_pdx_tree(path)['children'] if n['name']=='object')
    overrides=preview_overrides(objects['children'],list(fields(mesh['nodes'],'meshsettings')))
    result=inspect(state,{'mesh':str(path)})
    part=result['part']
    part['scale']=float(scalar(mesh['nodes'],'scale') or 1)*float(scalar(entity['nodes'],'scale') or 1)
    for row,raw in zip(part['materials'],slots(path)):
        slot=overrides.get((row['name'],row['index']),[])
        for ch in CHANNELS:
            value=scalar(slot,'texture_'+ch) or raw[ch]
            if value:
                try:row[ch]=graph.file(value,info['relative'])['path']
                except ValueError:row[ch]=''
    part['animations']=[]
    from infantry_pose import infantry,declared_idle
    bones={k[5:] for k in part['anchors'] if k.startswith('bone/')}
    if infantry(bones):
        try:
            clip=declared_idle(path,graph.dependencies,nodes=mesh['nodes'],graph=graph,entity=entity['nodes'])
            if clip and set(joints(clip))==bones:part['animations']=[dict(state='idle',file=str(clip))]
        except (OSError,ValueError,IndexError,TypeError,KeyError):pass
    result['warnings']=['仅提取当前主网格、缩放和贴图。原实体的挂件、动作和特效请另行配置。']
    return result


def inspect(state,q):
    if q.get('from_uid'):return from_model(state,q['from_uid'])
    path=local(q['mesh'],('.mesh',)) if q.get('mesh') else None
    folder=Path(q['folder']) if q.get('folder') else (path.parent if path else None)
    if not folder or not folder.is_absolute() or not folder.is_dir():raise ValueError('请选择模型文件夹')
    folder=folder.resolve()
    found=collect(folder,bool(q.get('folder')))
    meshes=[str(p) for k,items in found.items() if k.endswith('.mesh') for p in items]
    if not meshes:raise ValueError('目录中没有 .mesh 文件')
    if not path and len(meshes)>1:return dict(meshes=meshes,warnings=['找到多个网格，请为当前部件选择其中一个。'])
    path=path or Path(meshes[0])
    if not path.is_relative_to(folder):raise ValueError('模型位于所选文件夹之外')
    warnings=[]
    materials=slots(path)
    for row in materials:
        required=['diffuse']
        for ch in CHANNELS:
            value=row[ch]
            if value and ch!='diffuse':required.append(ch)
            choices=found[Path(value).name.casefold()] if value else []
            nearby=[p for p in choices if p.parent==path.parent]
            exact=(path.parent/value).resolve() if value and not Path(value).is_absolute() else None
            picks=[exact] if exact in choices else nearby or choices
            row[ch]=str(picks[0]) if len(picks)==1 else ''
            if not row[ch] and ch in required:
                warnings.append(f"{row['name']} [{row['index']}] {LABELS[ch]}贴图"+('重名' if choices else '未找到')+'，请指定 '+value)
        row['required']=required
    points=anchors(read_pdx_tree(path))
    bones={k[5:] for k in points if k.startswith('bone/')}
    clips=defaultdict(list)
    candidates=[p for k,items in found.items() if k.endswith('.anim') for p in items]
    if bones and len(candidates)<=80:
        for anim in candidates:
            match=re.search(r'(?:^|[_ .-])(idle|move|attack|retreat|support_attack)$',anim.stem,re.I)
            if not match or (len(meshes)>1 and not anim.stem.lower().startswith(path.stem.lower()+'_')):continue
            try:
                if set(joints(anim))==bones:clips[match[1].lower()].append(anim)
            except (ValueError,OSError):continue
    from infantry_pose import infantry,declared_idle
    if infantry(bones):
        try:
            clip=declared_idle(path,[(state.get('project') or {}).get('game_root')])
            if clip and set(joints(clip))==bones:clips['idle']=[clip]
        except (OSError,ValueError,IndexError,TypeError,KeyError):
            warnings.append('无法读取声明的待机动作，可手动添加 idle。')
    animations=[dict(state=k,file=str(v[0])) for k,v in clips.items() if len(v)==1]
    if len(candidates)>len(animations):warnings.append('目录中有未自动匹配的动画，可按状态手动添加。')
    part=dict(mesh=str(path),materials=materials,anchors=list(points),animations=animations,
              parent=-1,anchor='',offset=[0,0,0],angles=[0,0,0],scale=1,role='body')
    return dict(meshes=meshes,part=part,warnings=warnings)
