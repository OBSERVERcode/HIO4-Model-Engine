"""Place weighted wheel centres at the declared idle offsets in a static PDX preview."""
import math
import re
from pathlib import Path
from hio4_preview_graph import stamp
from hio4_source_scan import fields, scalar
from native_fields import read_nodes


def idle_offsets(graph,mesh,info,read_tree):
    """Resolve a unique idle declaration next to the mesh, without guessing .anim names."""
    ids={scalar(a,'type') for a in fields(mesh,'animation')
         if isinstance(a,list) and scalar(a,'id')=='idle'}
    if len(ids)!=1 or None in ids:return {}
    folder=Path(info['path']).parent
    graph.watched[str(folder)]=stamp(folder)
    matches=set()
    for asset in folder.glob('*.asset'):
        if not asset.resolve().is_relative_to(folder):continue
        graph.watched[str(asset)]=stamp(asset)
        for node in fields(read_nodes(asset),'animation'):
            if isinstance(node,list) and scalar(node,'name') in ids:
                matches.add(scalar(node,'file'))
    if len(matches)!=1 or None in matches:return {}
    filename=matches.pop()
    if not filename.lower().endswith('.anim'):return {}
    clip=graph.file(filename,info['relative'])
    graph.used[clip['path']]=stamp(clip['path'])
    blocks=[n for n in read_tree(clip['path'],info_only=True)['children'] if n['name']=='info']
    if len(blocks)!=1:return {}
    joints=blocks[0]['children']
    offsets={j['name']:j['props'].get('t') for j in joints}
    return offsets if len(offsets)==len(joints) else {}


def bind_point(tx,point):
    # Inverse bind matrix, three column vectors followed by translation.
    # Its transpose is the inverse for a rigid (unscaled) basis.
    if len(tx)!=12 or len(point)!=3:raise ValueError
    basis=[tx[i:i+3] for i in (0,3,6)]
    for i,a in enumerate(basis):
        for j,b in enumerate(basis):
            if abs(sum(x*y for x,y in zip(a,b))-int(i==j))>.001:raise ValueError
    return tuple(sum(axis[i]*(point[i]-tx[9+i]) for i in range(3)) for axis in basis)


def wheel_shifts(obj,load_idle):
    skeletons=[n for n in obj['children'] if n['name']=='skeleton']
    if len(skeletons)!=1 or not load_idle:return {}
    bones=skeletons[0]['children']
    wheels=[b for b in bones if re.fullmatch(r'wheel_?\d+',b['name'],re.I)]
    if not wheels:return {}
    try:
        offsets=load_idle()
        if not offsets:return {}
        by_index={b['props']['ix'][0]:b for b in bones}
        if len(by_index)!=len(bones) or len(offsets)!=len(bones):return {}
        if {b['name'] for b in bones}!=offsets.keys():return {}
        shifts={}
        for wheel in wheels:
            props=wheel['props']
            parent=by_index[props['pa'][0]]['props']
            old=bind_point(props['tx'],(0,0,0))
            new=bind_point(parent['tx'],offsets[wheel['name']])
            delta=tuple(b-a for a,b in zip(old,new))
            if math.dist(old,new)>1e-4:shifts[props['ix'][0]]=delta
        return shifts
    except (OSError,ValueError,KeyError,TypeError,IndexError,RecursionError):
        # Missing or incompatible animation must not break the underlying model.
        return {}


def wheel_positions(node,positions,shifts):
    skins=[n['props'] for n in node['children'] if n['name']=='skin']
    if not shifts or len(skins)!=1:return positions
    indices=skins[0].get('ix',[])
    weights=skins[0].get('w',[])
    if not isinstance(indices,list) or not isinstance(weights,list):return positions
    if len(indices)!=len(weights) or len(indices)!=len(positions)//3*4:return positions
    result=positions.copy()
    for i,(bone,weight) in enumerate(zip(indices,weights)):
        if not weight or bone not in shifts:continue
        start=i//4*4
        if not 0<weight<=1 or abs(sum(weights[start:start+4])-1)>.001:return positions
        for axis,value in enumerate(shifts[bone]):
            result[i//4*3+axis]+=value*weight
    return result

