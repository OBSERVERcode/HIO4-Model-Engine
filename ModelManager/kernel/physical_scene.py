"""Compile local parts into a self-contained native dependency graph."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
from hio4_core import new_uid
from hio4_mesh_preview import read_pdx_tree,decode_mesh
from hio4_physical import KINDS,_prune_unreferenced,assembly_inventory
from hio4_source_graph import SourceGraph
from scene_files import CHANNELS,LABELS,local,slots,joints
from scene_transform import IDENTITY,ZERO,anchors,compose,place,rewrite,socket,vector


def build(scene,preview=False):
    raw_parts=scene['parts']
    if not 1<=len(raw_parts)<=24:raise ValueError('组合需要 1 至 24 个部件')
    parts=[]
    labels=[]
    frames=[]
    points=[]
    assets={}
    extras=[bytearray() for _ in raw_parts]
    geometry=[]
    warnings=[]
    textures={}
    total=0
    paths={}
    def register(path):
        nonlocal total
        if path not in paths:
            total+=path.stat().st_size
            if total>256*1024**2:raise ValueError('组合资源超过 256 MB')
            data=path.read_bytes()
            key=hashlib.sha256(data).hexdigest()[:24]+path.suffix.lower()
            assets.setdefault(key,data)
            paths[path]=key
        return paths[path]

    for i,raw in enumerate(raw_parts):
        path=local(raw['mesh'],('.mesh',))
        if len(raw.get('animations',[]))>64:raise ValueError('每个部件最多 64 个动画状态')
        mesh=register(path)
        labels.append(raw.get('label') or path.name)
        tree=read_pdx_tree(path)
        joints_here=anchors(tree)
        points.append(joints_here)
        parent=raw.get('parent',-1)
        scale=float(raw.get('scale',1))
        if not .0001<=scale<=1000:raise ValueError('缩放范围为 0.0001 至 1000')
        if type(parent)!=int or (not 0<=parent<i if i else parent!=-1):
            raise ValueError('父部件必须在当前部件之前')
        part=dict(mesh=mesh,materials=[],animations=[],parent=parent,scale=scale,
                  role=raw.get('role','body'),anchor=raw.get('anchor','') if i else '',
                  offset=vector(raw.get('offset',ZERO)),angles=vector(raw.get('angles',ZERO)))
        if i:
            frame,record=socket(points[parent],part,'mmp_socket_'+str(i))
            extras[parent].extend(record)
            frames.append(compose(frames[parent],frame))
        else:frames.append((IDENTITY,ZERO,scale))
        if not 1e-6<=frames[-1][2]<=1e6:raise ValueError('组合累计缩放超出范围')
        actual=slots(path)
        if len(actual)!=len(raw['materials']):raise ValueError('网格材质已变更，请重新识别')
        for source,row in zip(actual,raw['materials']):
            if (source['name'],source['index'])!=(row['name'],row['index']):
                raise ValueError('材质槽不匹配，请重新识别')
            mat=dict(name=row['name'],index=row['index'],required=[])
            for ch in CHANNELS:
                if source[ch] or ch=='diffuse':
                    mat['required'].append(ch)
                    if not preview and not row.get(ch):raise ValueError(f"部件 {i+1} · {row['name']} [{row['index']}] 缺少{LABELS[ch]}贴图")
                mat[ch]=register(local(row[ch],('.dds','.tga'))) if row.get(ch) else ''
            part['materials'].append(mat)
        idle={}
        clip_path=None
        used=set()
        for clip in raw.get('animations',[]):
            state=clip['state'].strip()
            if not re.fullmatch('[a-zA-Z][a-zA-Z_0-9]{0,47}',state) or state.lower() in used:
                raise ValueError('动画状态必须为不重复的英文标识符')
            used.add(state.lower())
            animation=local(clip['file'],('.anim',))
            joint_map=joints(animation)
            if joint_map.keys()!={k[5:] for k in joints_here if k.startswith('bone/')}:
                raise ValueError('动画与当前网格骨骼不匹配 '+animation.name)
            if state=='idle':idle=joint_map;clip_path=animation
            part['animations'].append(dict(state=state,file=register(animation)))
        parts.append(part)
        if preview:
            from infantry_pose import apply_pose,infantry
            surfaces=decode_mesh(path,load_idle=lambda:idle,tree=tree)
            if infantry(k[5:] for k in joints_here if k.startswith('bone/')) and not scene.get('bind_pose'):
                try:
                    if not apply_pose(tree,surfaces,clip_path,read_pdx_tree,joints_here):
                        warnings.append(f'部件 {i+1} 没有待机动画，显示绑定姿势。可添加 idle 动画。')
                except (ValueError,KeyError,TypeError,IndexError,OverflowError):
                    warnings.append(f'部件 {i+1} 的待机骨骼无法匹配，显示绑定姿势。')
            for surface,mat in zip(surfaces,part['materials']):
                place(surface,frames[-1])
                for ch in CHANNELS:
                    key=mat[ch]
                    if not key:continue
                    surface['texture' if ch=='diffuse' else ch]=key
                    if key not in textures:
                        textures[key]=dict(extension=Path(key).suffix,data=base64.b64encode(assets[key]).decode())
                geometry.append(surface)
    if preview:
        return dict(parts=geometry,textures=textures,scale=1,warnings=warnings,entity='组合',mesh='PDX')
    signature=hashlib.sha256(json.dumps(parts,sort_keys=True).encode()).hexdigest()[:24]
    prefix='mmp_'+signature
    folder='gfx/models/units/'+prefix+'/'
    files={folder+k:v for k,v in assets.items() if not k.endswith('.mesh')}
    gfx=['objectTypes = {']
    declarations=[]
    clips=[]
    for i,part in enumerate(parts):
        name=f'{prefix}_p{i}'
        materials={(row['name'],row['index']):{k:row[ch] for ch,k in CHANNELS.items() if row[ch]} for row in part['materials']}
        target=folder+f'p{i}.mesh'
        files[target]=rewrite(assets[part['mesh']],materials,extras[i])
        original='inputs/'+part['mesh']
        files[original]=assets[part['mesh']]
        part['mesh']=original
        part['anchors']=list(points[i])
        part['label']=labels[i]
        for row in part['materials']:
            for ch in CHANNELS:
                if row[ch]:row[ch]=folder+row[ch]
        gfx.append(f' pdxmesh = {{ name = "{name}_mesh" file = "{target}"')
        entity=[f'entity = {{ name = "{name}_entity" pdxmesh = "{name}_mesh" scale = {part["scale"]:.8f}']
        if any(a['state']=='idle' for a in part['animations']):entity.append(' default_state = "idle"')
        for clip in part['animations']:
            state=clip['state']
            tag=f'{name}_{state}_anim'
            clips.append(f'animation = {{ name = "{tag}" file = "{clip["file"]}" }}')
            clip['file']=folder+clip['file']
            gfx.append(f'  animation = {{ id = "{state}" type = "{tag}" }}')
            entity.append(f' state = {{ name = "{state}" animation = "{state}" }}')
        for j,child in enumerate(parts):
            if child['parent']==i:
                entity.append(f' attach = {{ name = "part{j}" mmp_socket_{j} = "{prefix}_p{j}_entity" }}')
        gfx.append(' }')
        declarations.insert(0,'\n'.join(entity+['}']))
    files[f'gfx/entities/{prefix}.gfx']='\n'.join(gfx+['}','']).encode()
    files[f'gfx/entities/{prefix}.asset']=('\n'.join(declarations)+'\n').encode()
    if clips:files[folder+'animations.asset']=('\n'.join(clips)+'\n').encode()
    return prefix+'_p0_entity',files,parts


def data_root():
    return Path(os.environ.get('HIO4_MANAGER_DATA') or Path(__file__).resolve().parents[1]/'data').resolve()


def validate_graph(root,entity):
    graph=SourceGraph(root,asset_mode=True)
    result=graph.resolve(dict(entity=entity),include_declarations=False,reference_only=True)
    if result['unresolved']:raise ValueError('组合依赖缺失 '+' · '.join(result['unresolved']))


def save_scene(state,q,commit):
    model=next((m for m in state['models'] if m['model_uid']==q['model_uid'] and not m.get('deleted')),None)
    if not model:raise ValueError('请先保存型号')
    entity,files,parts=build(q['scene'])
    old=model.get('appearance_uid'),model.get('source_uid')
    source_uid=new_uid()
    root=data_root()/'library'/source_uid
    root.mkdir(parents=True)
    try:
        rows=[]
        for key,data in files.items():
            path=root/key
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
            if key.startswith('gfx/'):
                rows.append(dict(resource_uid=new_uid(),source_uid=source_uid,relative_path=key,
                    original_path=str(path),file_type=KINDS[path.suffix],size=len(data),
                    sha256=hashlib.sha256(data).hexdigest(),usage='base'))
        for part in parts:
            part['mesh']=str(root/part['mesh'])
            for mat in part['materials']:
                for ch in CHANNELS:
                    if mat[ch]:mat[ch]=str(root/mat[ch])
            for clip in part['animations']:clip['file']=str(root/clip['file'])
        validate_graph(root,entity)
        name=model.get('name_zh') or model.get('name_en') or entity
        state['sources'].append(dict(source_uid=source_uid,name=name,root_path=str(root),kind='physical',usage='base'))
        state['resources'].extend(rows)
        appearance=new_uid()
        recipe=dict(source_path=str(root),entity=entity,dependency_roots=[],scene=dict(parts=parts))
        state['appearances'].append(dict(appearance_uid=appearance,source_uid=source_uid,name=name,
            resource_uids=[r['resource_uid'] for r in rows],model_binding=dict(source_entity=entity,source_recipe=recipe)))
        for key in ('source_mesh_override','reuse_model_uid','source_mesh'):
            model.pop(key,None)
        model.update(source_uid=source_uid,appearance_uid=appearance,source_entity=entity,
                     source_recipe=recipe,source_inventory=assembly_inventory(model,entity))
        _prune_unreferenced(state,*old)
        report=dict(files=len(rows),warnings=[],entity=entity)
        commit()
        return report
    except Exception:
        shutil.rmtree(root,ignore_errors=True)
        raise


def deliver(state,ids,destination=None,*,prefixes=None):
    """Only emit regenerated bytes that match the saved graph and inventory."""
    seen=set()
    for model in state['models']:
        if model['model_uid'] not in ids:continue
        recipe=model.get('source_recipe') or {}
        if not recipe.get('scene'):continue
        root=Path(recipe['source_path']).resolve()
        library=(data_root()/'library').resolve()
        if root.parent!=library or not re.fullmatch('[a-f0-9-]{36}',root.name):
            raise ValueError('组合资源不在本地模型库中')
        entity,files,_=build(recipe['scene'])
        if entity!=recipe['entity'] or entity!=model.get('source_entity'):raise ValueError('组合内容已变更，请重新保存')
        for key,data in files.items():
            path=(root/key).resolve()
            if not path.is_relative_to(root) or not path.is_file() or path.read_bytes()!=data:
                raise ValueError('组合资源缺失或有改动 '+key)
            # Split generated references only after validating the saved scene bytes.
            if destination and (prefix:=(prefixes or {}).get(model['model_uid'])):
                original=entity.removesuffix('_p0_entity')
                key=key.replace(original,prefix)
                if key.endswith(('.gfx','.asset')):
                    data=data.replace(original.encode(),prefix.encode())
            if destination and key.startswith('gfx/') and key not in seen:
                target=destination/key
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as output:output.write(data)
                seen.add(key)
    return len(seen)


def export_scene(state,uid):
    folder=data_root()/'exports'
    folder.mkdir(parents=True,exist_ok=True)
    from local_mod import identity
    from owned_assets import isolate
    from semantic_assets import Names
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        stage=Path(temp)/'stage'
        patch=stage/'mod'/identity(state['project'])
        count=deliver(state,{uid},patch)
        if not count:raise ValueError('请先保存组合')
        source=next(m['source_entity'] for m in state['models'] if m['model_uid']==uid)
        binding=dict(uid=uid,entity=source,export_mode='managed')
        isolate(stage,patch,state,[binding],{'跨国':{'models':{}},'原生池':[]})
        entity=binding['entity']
        validate_graph(patch,entity)
        taken=Names()
        taken.used.update(p.name.casefold() for p in folder.iterdir())
        name=taken.take(entity.removesuffix('_entity'))
        final=folder/name
        patch=patch.rename(patch.with_name(name))
        desc=f'name="{name}"\n'
        (patch/'descriptor.mod').write_text(desc,'utf8')
        (patch.parent/(name+'.mod')).write_text(desc+f'path="{(final/"mod"/name).as_posix()}"\n','utf8')
        stage.rename(final)
    return dict(path=str(final),entity=entity,files=count)
