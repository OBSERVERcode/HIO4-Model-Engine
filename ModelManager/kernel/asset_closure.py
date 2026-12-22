"""Secondary declarations reached from entity events and physical-provider checks."""
from pathlib import Path
from hio4_source_scan import walk, scalar
from hio4_source_graph import declaration_signature

EFFECTS = ('particle','pdxparticle','soundeffect','sound','falloff','light')


def edges(kind,nodes):
    for node in walk(nodes):
        field,token = (node['key'] or '').lower(),node['value']
        if not isinstance(token,str) or not token:
            continue
        if kind=='pdxparticle' and field=='type':
            yield 'particle',token
        elif kind=='soundeffect' and field in ('sound','falloff'):
            yield field,token
        elif kind=='entity' and field in ('particle','light','soundeffect'):
            yield field,token


def effects(graph,items,seen,blocks,copy):
    def visit(category,name):
        d = graph.definition(category,name)
        node = d['node']
        kind = node['key'].lower()
        body = node['value']
        key = (kind,name)
        sig = declaration_signature(body)
        if key in seen:
            if seen[key]!=sig:
                raise ValueError('跨来源特效声明冲突 '+name)
            return
        seen[key] = sig
        rel = Path(d['relative'])
        blocks[rel.parent/('zz_mmp_effects'+rel.suffix.lower())].append(node['code'])
        for field,token in edges(kind,body):
            visit(field,token)
        for n in walk(body):
            if (n['key'] or '').lower() in ('file','texturefile') and isinstance(n['value'],str):
                copy(graph.file(n['value'],d['relative']))
    for item in items:
        visit(item['kind'],item['name'])


def verify_effects(graph,owned):
    seen = set()
    def visit(category,name):
        if (category,name) in seen:
            return
        seen.add((category,name))
        record = graph.definition(category,name)
        if record['layer'] != len(graph.roots)-1:
            raise ValueError('仍在引用外部声明 '+name)
        kind = record['node']['key'].lower()
        body = record['node']['value']
        for k,v in edges(kind,body):
            visit(k,v)
        if kind in EFFECTS:
            for n in walk(body):
                if (n['key'] or '').lower() in ('file','texturefile') and isinstance(n['value'],str):
                    graph.file(n['value'],record['relative'])
    for name in owned:
        visit('entity',name)
    return len(seen)


def check_paths(graph,inputs):
    from independent_assets import digest
    result = {}
    for rel,expected in inputs.items():
        info = graph.files.get(rel.lower())
        if not info:
            raise ValueError('依赖文件缺失或目录被屏蔽 '+rel)
        path = Path(info['path'])
        actual = digest(path)
        if actual!=expected:
            raise ValueError('依赖文件被覆盖或已变化 '+rel+' · '+str(path))
        result[rel] = dict(sha256=actual,provider=graph.roots[info['layer']].name)
    return result
