"""Read-only PDX preview with infantry idle skinning and wheel offsets. No animation playback."""
import project_layers
import base64
import json
import math
import struct
from pathlib import Path
from hio4_source_scan import scalar, walk
from wheel_pose import idle_offsets, wheel_shifts, wheel_positions
from hio4_preview_graph import PreviewGraph, cache_path, read_cache, write_cache, valid, stamp

def paired_host_materials(objects,settings,key):
    """Recover a duplicated index only for a uniquely identified two-part mesh."""
    name,index=key
    if len(settings)!=2 or index!=0:return
    if any(scalar(s,'name')!=name or scalar(s,'index')!='0' for s in settings):return
    matching=[o for o in objects if o['name']==name]
    if len(matching)!=1:return
    parts=[n for n in matching[0]['children'] if n['name']=='mesh']
    if len(parts)!=2:return
    result={}
    for i,part in enumerate(parts):
        materials=[n['props'] for n in part['children'] if n['name']=='material']
        if len(materials)!=1:return
        shader=materials[0].get('shader')
        if not shader or shader.casefold()=='collision':return
        candidates=[s for s in settings if scalar(s,'shader')==shader]
        if len(candidates)!=1:return
        slot=candidates[0]
        # The reassigned slot must corroborate both the shader and the texture.
        diffuse=scalar(slot,'texture_diffuse')
        if not diffuse or (i==1 and diffuse!=materials[0].get('diff')):return
        result[name,i]=slot
    if result[name,0] is not result[name,1]:return result


def preview_overrides(objects, settings, *, host_notes=None):
    """Resolve anonymous meshsettings only when they address a single slot."""
    if not settings:
        return {}
    slots = [(obj['name'], i) for obj in objects
             for i, _ in enumerate(n for n in obj['children'] if n['name'] == 'mesh')]
    overrides = {}
    for slot in settings:
        name, raw = scalar(slot, 'name'), scalar(slot, 'index')
        # Named settings retain the existing default index of zero.
        index = int(raw or 0) if name or raw is not None else None
        candidates = [key for key in slots if (not name or key[0] == name)
                      and (index is None or key[1] == index)]
        if len(candidates) != 1:
            continue
        key = candidates[0]
        if key in overrides:
            recovered=paired_host_materials(objects,settings,key) if host_notes is not None else None
            if recovered:
                host_notes.append(f'{key[0]} 重复声明材质槽 0，预览按网格着色器与内嵌贴图区分槽 0 和 1')
                return recovered
            raise ValueError('同一材质槽存在多个覆盖声明，不能确定预览')
        overrides[key] = slot
    return overrides

def read_pdx_tree(path,*,info_only=False):
    path=Path(path)
    if path.stat().st_size>64*1024*1024:raise ValueError('模型超过 64 MB 预览上限')
    data=path.read_bytes()
    if data[:4]!=b'@@b@':raise ValueError('不支持的 PDX mesh 文件头')
    pos=4;root={'name':'root','props':{},'children':[]};stack=[root]
    def take(n):
        nonlocal pos
        if n<0 or pos+n>len(data):raise ValueError('模型数据截断')
        raw=data[pos:pos+n];pos+=n;return raw
    def string():
        nonlocal pos
        end=data.find(b'\0',pos)
        if end<0:raise ValueError('模型节点名未结束')
        value=data[pos:end].decode('latin1');pos=end+1;return value
    while pos<len(data):
        marker=take(1)
        if marker==b'[':
            depth=1
            while pos<len(data) and data[pos:pos+1]==b'[':pos+=1;depth+=1
            if depth>len(stack) or depth>64:raise ValueError('模型节点层级无效')
            name=string()
            # Only the initial joint transforms are needed, not the frame arrays.
            if info_only and depth==1 and name=='samples':break
            node={'name':name,'props':{},'children':[]}
            stack=stack[:depth];stack[-1]['children'].append(node);stack.append(node)
        elif marker==b'!':
            name=take(take(1)[0]).decode('latin1');typ=take(1);count=struct.unpack('<i',take(4))[0]
            if count<0 or count>12000000:raise ValueError('模型数组长度无效')
            if typ in (b'f',b'i'):
                value=list(struct.unpack('<'+str(count)+typ.decode(),take(count*4)))
                if typ==b'f' and any(not math.isfinite(v) for v in value):raise ValueError('模型包含非有限数值')
            elif typ==b's' and count==1:value=take(struct.unpack('<i',take(4))[0]).rstrip(b'\0').decode('latin1')
            else:raise ValueError('不支持的 PDX 属性格式')
            stack[-1]['props'][name]=value
        else:raise ValueError('模型记录标记无效')
    return root


def decode_mesh(path,settings=(),*,host_notes=None,load_idle=None,tree=None):
    """Decode visible PDX surfaces only. Slot numbers include non-rendered meshes."""
    root=tree or read_pdx_tree(path)
    objects=next((x for x in root['children'] if x['name']=='object'),None)
    if not objects:raise ValueError('模型缺少 object')
    overrides=preview_overrides(objects['children'],settings,host_notes=host_notes)
    parts=[]
    for obj in objects['children']:
        shifts=wheel_shifts(obj,load_idle)
        for part_index,node in enumerate(x for x in obj['children'] if x['name']=='mesh'):
            slot=overrides.get((obj['name'],part_index),[])
            material=next((x['props'] for x in node['children'] if x['name']=='material'),{})
            shader=scalar(slot,'shader') or material.get('shader')
            # Collision geometry can be textured or named like an ordinary mesh.
            if isinstance(shader,str) and shader.strip().casefold()=='collision':
                continue
            props=node['props'];positions=props.get('p',[]);indices=props.get('tri',[]);uv=props.get('u0',[]);normals=props.get('n',[])
            n=len(positions)//3
            if not n or len(positions)%3 or len(indices)%3 or any(i<0 or i>=n for i in indices):raise ValueError('无效顶点或三角形索引')
            if uv and len(uv)!=n*2:raise ValueError('UV 数量与顶点不符')
            if normals and len(normals)!=n*3:raise ValueError('法线数量与顶点不符')
            positions=wheel_positions(node,positions,shifts)
            # PDX is Y-up, left handed. Mirror Z and reverse winding for Three.js.
            positions=[-v if i%3==2 else v for i,v in enumerate(positions)]
            normals=[-v if i%3==2 else v for i,v in enumerate(normals)]
            indices=[v for i in range(0,len(indices),3) for v in (indices[i],indices[i+2],indices[i+1])]
            uv=[1-v if i%2 else v for i,v in enumerate(uv)]
            parts.append(dict(name=obj['name'],index=part_index,positions=positions,normals=normals,uv=uv,indices=indices,diffuse=material.get('diff'),shader=shader))
            if slot:parts[-1]['texture_override']=scalar(slot,'texture_diffuse')
    if not parts:raise ValueError('模型没有可显示的网格')
    return parts


def held_weapon(nodes):
    # Only one idle weapon. Alternate hands, the back and root are animation slots.
    choices=set()
    for node in nodes:
        block=node['value']
        if (node['key'] or '').lower()!='attach' or not isinstance(block,list):continue
        slot=scalar(block,'name')
        for item in block:
            joint=item['key'] or ''
            if joint.lower()=='right_hand_node' and isinstance(item['value'],str):
                choices.add((slot,joint,item['value']))
    primary={c for c in choices if c[0]=='rifle1'} or choices
    if len(primary)>1:raise ValueError('右手挂接不唯一')
    return next(iter(primary),None)


def weapon_parts(graph,nodes,points):
    from scene_transform import socket, place, ZERO
    item=held_weapon(nodes)
    if item is None:return [],None
    slot,joint,target=item
    key=next((prefix+joint for prefix in ('locator/','bone/') if prefix+joint in points),None)
    if not key:raise ValueError('缺少挂点 '+joint)
    child=graph.effective('entity',target)
    name=scalar(child['nodes'],'pdxmesh')
    if not name:raise ValueError('手持实体缺少网格 '+target)
    mesh=graph.effective('pdxmesh',name)
    info=graph.file(scalar(mesh['nodes'],'file'),mesh['relative'])
    scale=float(scalar(mesh['nodes'],'scale') or 1)*float(scalar(child['nodes'],'scale') or 1)
    if not math.isfinite(scale) or scale<=0:raise ValueError('手持实体缩放无效')
    frame,_=socket(points,dict(anchor=key,offset=ZERO,angles=ZERO,scale=scale),'_preview_hand')
    if frame[2]<=0:raise ValueError('右手挂点在当前姿态不可见')
    settings=[n['value'] for n in mesh['nodes'] if n['key']=='meshsettings' and isinstance(n['value'],list)]
    parts=decode_mesh(info['path'],settings)
    for part in parts:
        place(part,frame)
        part.update(attachment=target,attachment_slot=slot,attachment_node=joint)
    return parts,info['relative']

def preview_recipe(recipe,mesh_override=None,*,graph_class=PreviewGraph):
    key=json.dumps(['visible-parts-v12',recipe,mesh_override],sort_keys=True)
    cached_path=cache_path('preview',key)
    cached=read_cache(cached_path)
    if cached and valid(cached['stamps']):return cached['result']
    graph=graph_class(recipe['source_path'],recipe.get('dependency_roots',[]))
    entity=graph.effective('entity',recipe['entity'])
    # Both project imports and host previews must pose the visible vehicle, not
    # the carrier's invisible triangle. Keep explicit mesh overrides authoritative.
    if not mesh_override and scalar(entity['nodes'],'pdxmesh')=='motorized_frame_mesh':
        vehicles={a['value'] for n in entity['nodes'] if n['key']=='attach' and isinstance(n['value'],list)
                  for a in n['value'] if a['key']=='vehicle' and isinstance(a['value'],str) and a['value']}
        if len(vehicles)==1:entity=graph.effective('entity',vehicles.pop())
    mesh_name=mesh_override or scalar(entity['nodes'],'pdxmesh')
    if not mesh_name:raise ValueError('该 Entity 没有自身网格；纯组合预览留待下一阶段')
    mesh=graph.effective('pdxmesh',mesh_name)
    info=graph.file(scalar(mesh['nodes'],'file'),mesh['relative'])
    warnings=[]
    settings=[n['value'] for n in mesh['nodes'] if n['key']=='meshsettings' and isinstance(n['value'],list)]
    notes=[] if recipe.get('host_visible') else None
    def load_idle():
        return idle_offsets(graph,mesh['nodes'],info,read_pdx_tree)
    from infantry_pose import infantry,skeleton,declared_idle,apply_pose
    tree=read_pdx_tree(info['path'])
    parts=decode_mesh(info['path'],settings,host_notes=notes,load_idle=load_idle,tree=tree)
    weapon_context=None
    if any(infantry(b['name'] for b in bones) for bones in skeleton(tree)):
        from scene_transform import anchors
        points=anchors(tree)
        try:
            clip=declared_idle(info['path'],recipe.get('dependency_roots',[]),nodes=mesh['nodes'],graph=graph)
            if not apply_pose(tree,parts,clip,read_pdx_tree,points,normalize=True):
                warnings.append('没有找到人物待机动画，显示绑定姿势。')
        except (OSError,ValueError,IndexError,KeyError,TypeError,OverflowError):
            warnings.append('无法匹配人物待机动画，显示绑定姿势。')
        try:
            extra,weapon_context=weapon_parts(graph,entity['nodes'],points)
            parts.extend(extra)
        except (OSError,ValueError,IndexError,KeyError,TypeError,OverflowError,struct.error) as exc:
            warnings.append('手持挂接预览失败 · '+str(exc))
    textures={}
    for part in parts:
        texture=part.pop('texture_override',None) or part['diffuse']
        if not texture:continue
        try:
            file=graph.file(texture,weapon_context if 'attachment' in part else info['relative'])['path']
            if file not in textures:
                p=Path(file)
                if p.stat().st_size>32*1024*1024:raise ValueError('贴图超过预览上限')
                textures[file]={'extension':p.suffix.lower(),'data':base64.b64encode(p.read_bytes()).decode()}
            part['texture']=file
        except ValueError as exc:warnings.append(str(exc))
    scale=float(scalar(mesh['nodes'],'scale') or 1)*float(scalar(entity['nodes'],'scale') or 1)
    if not math.isfinite(scale) or scale<=0:raise ValueError('无效缩放')
    result=dict(parts=parts,textures=textures,scale=scale,warnings=warnings,entity=recipe['entity'],mesh=mesh_name)
    if notes:result['materialNotes']=notes
    # Do not retain a result with unresolved textures; newly supplied files must be discovered.
    if not warnings:
        write_cache(cached_path,dict(stamps={**graph.watched,**graph.used},result=result))
    return result

def preview_model(db,q):
    from hio4_core import load
    main=load(db);states=[main]
    from hio4_portable import require_utt_assets, storage_loads
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='preparation'").fetchone():
        row=db.execute('SELECT payload FROM preparation WHERE id=1').fetchone()
        if row:states.insert(0,project_layers.read(db,'preparation',row[0])['state'])
    models={m['model_uid']:m for s in reversed(states) for m in s['models']}
    model=models.get(q.get('model_uid'));seen=set()
    while model and model.get('reuse_model_uid'):
        if model['model_uid'] in seen:raise ValueError('外观复用循环')
        seen.add(model['model_uid']);model=models.get(model['reuse_model_uid'])
    if not model:raise ValueError('请先保存型号后预览')
    if scene:=(model.get('source_recipe') or {}).get('scene'):
        from physical_scene import build
        return build(scene,preview=True)
    require_utt_assets(main)
    if recipe:=model.get('source_recipe'):
        try:return preview_recipe(recipe,model.get('source_mesh_override'))
        except ValueError as exc:
            # A game-root scan can index declarations inside installed DLC folders.
            # Only retry the exact missing root entity. Keep Mod and mesh overrides strict.
            from hio4_tier_plan import host
            project=main['project']
            root=project.get('game_root')
            if (not root or host(project)!='vanilla' or model.get('source_mesh_override')
                    or recipe.get('dependency_roots') or Path(recipe['source_path']).resolve()!=Path(root).resolve()
                    or str(exc)!='Missing definition: entity '+recipe['entity']
                    or not (model.get('source_inventory') or {}).get('special_projects')):raise
            from host_art import host_model
            return host_model(project,'@host:'+recipe['entity'])
    state=next(s for s in states if any(m['model_uid']==model['model_uid'] for m in s['models']))
    appearance=next((a for a in state['appearances'] if a['appearance_uid']==model.get('appearance_uid')),None)
    if not appearance:raise ValueError('型号尚未关联外观')
    source=next(s for s in state['sources'] if s['source_uid']==appearance['source_uid'])
    if appearance.get('texture_overrides') or appearance.get('inherits_uid'):
        raise ValueError('旧式外观覆盖尚未接入预览，请通过预备导入选择有效 Entity 和网格声明')
    entity=appearance.get('source_entity') or appearance.get('model_binding',{}).get('source_entity') or model.get('source_entity')
    if entity:return preview_recipe(dict(source_path=source['root_path'],dependency_roots=[main['project']['game_root']] if main['project'].get('game_root') else [],entity=entity))
    resources=[r for r in state['resources'] if r['source_uid']==source['source_uid'] and r['relative_path'].lower().endswith('.mesh')]
    if len(resources)!=1:raise ValueError('请通过预备导入选择具体 Entity 后预览')
    root=Path(source['root_path']).resolve();path=(root/resources[0]['relative_path']).resolve()
    if not path.is_relative_to(root):raise ValueError('无效模型路径')
    parts=decode_mesh(path);textures={};warnings=[]
    for part in parts:
        if not part['diffuse']:continue
        p=(path.parent/part['diffuse']).resolve()
        if not p.is_relative_to(root) or not p.is_file():warnings.append('缺少贴图：'+part['diffuse']);continue
        textures[str(p)]={'extension':p.suffix.lower(),'data':base64.b64encode(p.read_bytes()).decode()};part['texture']=str(p)
    return dict(parts=parts,textures=textures,scale=1,warnings=warnings)

