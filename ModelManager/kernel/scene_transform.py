"""PDX local frames, bind pose and per-material binary edits on copies only."""
import math
import struct
from hio4_source_graph import pdx_records
from wheel_pose import bind_point

ZERO = (0.,0.,0.)
IDENTITY = (1.,0.,0.,0.,1.,0.,0.,0.,1.)
UNIT = (0.,0.,0.,1.)


def vector(values, size=3):
    result = tuple(float(x) for x in values)
    if len(result)!=size or any(not math.isfinite(x) or abs(x)>100000 for x in result):
        raise ValueError('请检查挂点位置或旋转角度')
    return result


def rotate(r,v):
    a,b,c=v
    return (r[0]*a+r[1]*b+r[2]*c,r[3]*a+r[4]*b+r[5]*c,r[6]*a+r[7]*b+r[8]*c)


def compose(frame,local):
    r,t,s=frame
    u,v,k=local
    return (tuple(sum(r[i*3+x]*u[x*3+j] for x in range(3)) for i in range(3) for j in range(3)),
            tuple(a+s*b for a,b in zip(t,rotate(r,v))),s*k)


def quat(q):
    n=math.hypot(*q)
    if n<1e-8:raise ValueError('挂点四元数无效')
    return tuple(x/n for x in q)


def matrix(q):
    x,y,z,w=q
    return (1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),
            2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),
            2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y))


def multiply(q,p):
    x,y,z,w=q
    i,j,k,l=p
    return quat((w*i+x*l+y*k-z*j,w*j+y*l+z*i-x*k,w*k+z*l+x*j-y*i,w*l-x*i-y*j-z*k))


def anchors(tree):
    points={}
    for top in tree['children']:
        if top['name']=='locator':
            for node in top['children']:
                points['locator/'+node['name']]=node['props']
        elif top['name']=='object':
            for obj in top['children']:
                for skel in obj['children']:
                    if skel['name']=='skeleton':
                        for bone in skel['children']:
                            key='bone/'+bone['name']
                            tx=bone['props'].get('tx')
                            if key in points and points[key]['tx']!=tx:tx=None
                            points[key]=dict(tx=tx,pa=bone['name'])
    return points


def prop(key,value):
    head=b'!'+bytes([len(key)])+key.encode()
    if isinstance(value,str):
        data=value.encode('latin1')+b'\0'
        return head+b's'+struct.pack('<ii',1,len(data))+data
    return head+b'f'+struct.pack('<i',len(value))+struct.pack('<%df'%len(value),*value)


def socket(points,part,name):
    key=part['anchor']
    if key and key not in points:raise ValueError('挂点已不存在，请重新选择')
    if 'locator/'+name in points:raise ValueError('模型已有同名组合挂点')
    base=points.get(key,{})
    q=quat(vector(base.get('q',UNIT),4))
    p=tuple(a+b for a,b in zip(vector(base.get('p',ZERO)),rotate(matrix(q),part['offset'])))
    delta=UNIT
    for axis,angle in enumerate(part['angles']):
        h=math.radians(angle)/2
        spin=[0.,0.,0.,math.cos(h)]
        spin[axis]=math.sin(h)
        delta=multiply(spin,delta)
    q=multiply(q,delta)
    record=b'[['+name.encode()+b'\0'+prop('p',p)+prop('q',q)
    frame=matrix(q),p,part['scale']
    if parent:=base.get('pa'):
        bone=points.get('bone/'+parent,{})
        if 'posed' in bone:
            # Preview only. The native locator stays relative to its parent bone.
            return compose(bone['posed'],frame),record+prop('pa',parent)
        tx=bone.get('tx')
        if not tx:raise ValueError('挂点绑定的骨骼不存在或不唯一 '+parent)
        try:origin=bind_point(tx,ZERO)
        except ValueError:raise ValueError('当前骨骼带缩放，请改用自由坐标')
        frame=compose((tx[:9],origin,1),frame)
        record+=prop('pa',parent)
    return frame,record


def place(surface,frame):
    r,t,s=frame
    for key in ('positions','normals'):
        data=surface[key]
        for i in range(0,len(data),3):
            x,y,z=rotate(r,(data[i],data[i+1],-data[i+2]))
            if key=='positions':x,y,z=x*s+t[0],y*s+t[1],z*s+t[2]
            data[i:i+3]=(x,y,-z)


def rewrite(data,slots,extras):
    """Preserve unknown records, collision data and material shaders verbatim."""
    out=bytearray(data[:4])
    stack=[]
    current=None
    index=-1
    locator=False
    for start,end,key,_,_ in pdx_records(data):
        chunk=data[start:end]
        if key is None:
            depth=len(chunk)-len(chunk.lstrip(b'['))
            if current is not None and depth<=4:
                for channel,filename in current.items():out.extend(prop(channel,filename))
                current=None
            if depth==1 and locator and extras:
                out.extend(extras)
                extras=b''
            node=chunk[depth:-1].decode('latin1')
            stack=stack[:depth-1]+[node]
            if depth==1 and node=='locator':locator=True
            if stack[0]=='object':
                if depth==2:index=-1
                if depth==3 and node=='mesh':index+=1
                if depth==4 and node=='material' and stack[2]=='mesh':
                    current=slots.pop((stack[1],index),None)
        elif current is not None and key in ('diff','n','spec'):
            filename=current.pop(key,None)
            if filename:out.extend(prop(key,filename))
            continue
        out.extend(chunk)
    if current:
        for key,value in current.items():out.extend(prop(key,value))
    if slots:raise ValueError('缺少可写的网格材质槽')
    if extras:
        if not locator:out.extend(b'[locator\0')
        out.extend(extras)
    return bytes(out)
