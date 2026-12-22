"""Resolve a declared infantry idle and apply one static frame to skin and sockets."""
import math
from pathlib import Path

from hio4_preview_graph import stamp
from hio4_source_scan import fields, scalar, walk
from native_fields import read_nodes
from scene_transform import compose, matrix, quat, rotate, vector


def infantry(bones):
    names={n.lower().replace('_','') for n in bones}
    return bool({'head','backmidhead'} & names) and 'lefthand' in names and 'righthand' in names


def skeleton(tree):
    return [n['children'] for top in tree['children'] if top['name']=='object'
            for obj in top['children'] for n in obj['children'] if n['name']=='skeleton']


def declarations(folders,suffix,kind,match,watch):
    for folder in dict.fromkeys(folders):
        watch[str(folder)]=stamp(folder)
        for path in folder.glob('*'+suffix):
            if path.is_symlink() or path.stat().st_size>16*1024**2:continue
            watch[str(path)]=stamp(path)
            if match.lower() not in path.read_bytes().lower():continue
            for node in walk(read_nodes(path)):
                if (node['key'] or '').lower()==kind and isinstance(node['value'],list):
                    yield path,node['value']


def idle_id(entity):
    # State names and local animation IDs need not match. Prefer ordinary idle
    # over rare variants, otherwise follow the most probable declared branch.
    states=[s for s in fields(entity,'state') if isinstance(s,list) and scalar(s,'animation')]
    for name in dict.fromkeys(('idle',scalar(entity,'default_state'))):
        if not name:continue
        choices=[s for s in states if scalar(s,'name')==name]
        if choices:
            pick=max(choices,key=lambda s:(scalar(s,'animation')==name,float(scalar(s,'chance') or 1)))
            return scalar(pick,'animation')
    return 'idle'


def declared_idle(path,dependencies=(),*,nodes=None,graph=None,entity=()):
    """Require one exact mesh path, one idle type and one file at the winning layer."""
    path=Path(path).resolve()
    watch=graph.watched if graph is not None else {}
    gfx=next((p for p in path.parents if p.name.lower()=='gfx'),None)
    folders=[path.parent]
    if gfx:folders.extend([gfx/'entities',gfx/'models'/'units'])
    if nodes is None:
        matches=[]
        for file,mesh in declarations(folders,'.gfx','pdxmesh',path.name.encode(),watch):
            raw=(scalar(mesh,'file') or '').replace('\\','/')
            if not raw:continue
            if path in [(root/raw).resolve() for root in (file.parent,gfx.parent if gfx else path.parent)]:
                matches.append(mesh)
    else:matches=[nodes]
    local=idle_id(entity)
    ids={scalar(a,'type') for mesh in matches for a in fields(mesh,'animation')
         if isinstance(a,list) and scalar(a,'id')==local}
    if len(ids)!=1 or None in ids:return None
    tag=ids.pop()
    if graph is not None:
        # Isolated exports move the mesh independently from the .asset file.
        # Look up the animation in the same layered graph as the parent entity.
        clip=graph.effective('animation',tag)
        raw=scalar(clip['nodes'],'file')
        if not raw or not raw.lower().endswith('.anim'):return None
        return Path(graph.file(raw,clip['relative'])['path'])
    layers=[(gfx.parent if gfx else path.parent,folders)]
    for root in reversed(dependencies):
        if not root:continue
        root=Path(root).resolve()
        if root.name.lower()=='gfx':root=root.parent
        if root!=layers[0][0]:
            layers.append((root,[root/'gfx/models/units',root/'gfx/entities']))
    for root,places in layers:
        found=set()
        for asset,clip in declarations(places,'.asset','animation',tag.encode(),watch):
            if scalar(clip,'name')!=tag:continue
            raw=(scalar(clip,'file') or '').replace('\\','/')
            if not raw.lower().endswith('.anim') or Path(raw).is_absolute():return None
            actual=((root if raw.lower().startswith('gfx/') else asset.parent)/raw).resolve()
            if not actual.is_relative_to(root) or not actual.is_file():return None
            found.add(actual)
        if found:
            if len(found)!=1:return None
            animation=found.pop()
            if graph is not None:graph.used[str(animation)]=stamp(animation)
            return animation
    return None


def pose(bones,info,*,weighted=None):
    """PDX info stores frame-zero local TRS. tx is column-major inverse bind."""
    joints={j['name']:j['props'] for j in info['children']}
    # GEO MD uses back_mid_head for the head of the otherwise identical rig.
    names={b['name'] for b in bones}
    if (names-set(joints)=={'Root_source'} and set(joints)-names=={'Root'}
            and [b['name'] for b in bones if b['props'].get('pa',[-1])[0]<0]==['Root_source']
            and info['children'][0]['name']=='Root'):
        joints['Root_source']=joints.pop('Root')
    if names-set(joints)=={'back_mid_head'} and set(joints)-names=={'head'} and 'back_mid' in names:
        joints['back_mid_head']=joints.pop('head')
    by_index={b['props']['ix'][0]:b for b in bones}
    if len(by_index)!=len(bones) or len(joints)!=len(info['children']) or len(joints)!=len(bones) or set(joints)!={b['name'] for b in bones}:
        raise ValueError('待机动画与人物骨骼不匹配')
    frames={}
    def absolute(i,parents):
        if i in frames:return frames[i]
        if i in parents or len(parents)>128:raise ValueError('人物骨骼层级异常')
        bone=by_index[i]
        joint=joints[bone['name']]
        scale,=joint.get('s',[1.])
        local=matrix(quat(vector(joint['q'],4))),vector(joint['t']),scale
        parent=bone['props'].get('pa',[-1])[0]
        frame=compose(absolute(parent,parents|{i}),local) if parent>=0 else local
        if not 0<=frame[2]<=10000:raise ValueError('人物骨骼缩放异常')
        frames[i]=frame
        return frame
    transforms={}
    sockets={}
    for i,bone in by_index.items():
        frame=absolute(i,set())
        sockets[bone['name']]=frame
        # Hidden hand/back sockets may have degenerate inverse binds. A
        # locator uses its absolute pose and needs no skinning transform.
        if weighted is not None and i not in weighted:continue
        tx=vector(bone['props']['tx'],12)
        inverse=tuple(tx[col*3+row] for row in range(3) for col in range(3))
        transforms[i]=compose(frame,(inverse,tx[9:],1.))
    return transforms,sockets


def skin(node,positions,normals,transforms,*,normalize=False):
    weights=next((n['props'] for n in node['children'] if n['name']=='skin'),None)
    if not weights:return positions,normals
    ix,w=weights['ix'],weights['w']
    if len(ix)!=len(w) or len(w)!=len(positions)//3*4:raise ValueError('人物权重数量异常')
    vertices=[]
    directions=[]
    for k in range(0,len(w),4):
        start=k//4*3
        point=positions[start:start+3]
        normal=normals[start:start+3]
        v=[0.,0.,0.]
        n=[0.,0.,0.]
        total=0.
        for j in range(k,k+4):
            weight=w[j]
            # Source float32 exporters leave tiny negative residuals on unused
            # influences. Only the read-only, normalized preview tolerates them.
            if weight==0 or (normalize and -1e-8<=weight<0):continue
            if not 0<weight<=(1.00001 if normalize else 1) or ix[j] not in transforms:raise ValueError('人物骨骼索引或权重无效')
            r,t,s=transforms[ix[j]]
            p=rotate(r,point)
            d=rotate(r,normal) if normal else ()
            for axis in range(3):
                v[axis]+=weight*(p[axis]*s+t[axis])
                if normal:n[axis]+=weight*d[axis]
            total+=weight
        if total and abs(total-1)>.005 and not (normalize and .001<=total<=4):raise ValueError('人物骨骼权重异常')
        vertices.extend([x/total for x in v] if total else point)
        if normal:
            length=math.hypot(*n)
            directions.extend([x/length for x in n] if length else normal)
    return vertices,directions


def apply_pose(tree,surfaces,animation,read_tree,points=None,*,normalize=False):
    if not animation:return False
    blocks=[x for x in read_tree(animation,info_only=True)['children'] if x['name']=='info']
    if len(blocks)!=1:raise ValueError('找不到待机动画骨骼')
    updates=[]
    sockets={}
    for top in tree['children']:
        if top['name']!='object':continue
        for obj in top['children']:
            bones=next((n['children'] for n in obj['children'] if n['name']=='skeleton'),[])
            if not infantry(b['name'] for b in bones):continue
            weighted=None
            if normalize:
                weighted={i for mesh in obj['children'] if mesh['name']=='mesh'
                          for n in mesh['children'] if n['name']=='skin'
                          for i,w in zip(n['props']['ix'],n['props']['w']) if w>0}
            transforms,anchors=pose(bones,blocks[0],weighted=weighted)
            sockets.update(anchors)
            meshes=[n for n in obj['children'] if n['name']=='mesh']
            for surface in surfaces:
                if surface['name']!=obj['name']:continue
                mesh=meshes[surface['index']]
                data=mesh['props']
                p,n=skin(mesh,data['p'],data.get('n',[]),transforms,normalize=normalize)
                def mirror(values):return [-v if i%3==2 else v for i,v in enumerate(values)]
                updates.append((surface,mirror(p),mirror(n)))
    for surface,p,n in updates:surface.update(positions=p,normals=n)
    if points is not None:
        for name,frame in sockets.items():
            points['bone/'+name]['posed']=frame
    return bool(updates)
