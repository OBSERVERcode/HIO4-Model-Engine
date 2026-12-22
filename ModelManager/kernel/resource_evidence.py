"""Narrow, reproducible evidence for source declarations and embedded textures."""
from collections import Counter
from hio4_source_scan import fields, scalar, attachment_edges


def model_textures(options, context):
    """An embedded bare name cannot choose a UI image over a model resource."""
    mesh=(context or '').replace('\\','/').casefold()
    if not (mesh.startswith('gfx/models/') and mesh.endswith('.mesh')):
        return options
    def path(item):
        return item['relative'].replace('\\','/').casefold()
    models=[item for item in options if path(item).startswith('gfx/models/')]
    if models and all(path(item).startswith(('gfx/models/','gfx/interface/','interface/')) for item in options):
        return models
    return options


def motion_variant(graph, choices):
    """Require the same geometry, materials and non-animation settings.

    Use an existing complete declaration only. Never splice animation maps.
    A dedicated motion may replace a repeated placeholder, not another
    dedicated motion. Conflicting skins and competing complete sets stop.
    """
    from hio4_source_graph import declaration_signature
    base=None
    variants=[]
    for item in choices:
        nodes=item['node']['value']
        if not scalar(nodes,'file') or scalar(nodes,'clone') or item.get('alternatives'):return
        body=declaration_signature([n for n in nodes if n['key']!='animation'])
        if base is not None and base!=body:return
        base=body
        motions={}
        for block in fields(nodes,'animation'):
            if not isinstance(block,list) or len(block)!=2:return
            key,clip=scalar(block,'id'),scalar(block,'type')
            if not key or not clip or key in motions:return
            motions[key]=clip
        variants.append((item,motions,Counter(motions.values())))
    def covers(m,other,counts):
        return all(k in m and (m[k]==clip or
                   (counts[clip]>1 and clip in m.values() and m[k] not in other.values()))
                   for k,clip in other.items())
    winners=[(item,m) for item,m,_ in variants if m and all(covers(m,o,c) for _,o,c in variants)]
    if not winners or len({tuple(sorted(m.items())) for _,m in winners})!=1:return
    item,motions=winners[0]
    try:
        for clip in set(motions.values()):
            anim=graph.effective_view('animation',clip)
            path=scalar(anim['nodes'],'file')
            if not path:return
            graph.file(path,anim['relative'])
    except (ValueError,OSError):
        return
    return item


def hand_alias(graph,name):
    """An incomplete pose name needs two intact sibling sockets and one mesh."""
    import re
    match=re.fullmatch(r'(.+)_rifle_(left|right)_entity',name)
    if not match:return
    stem,side=match.groups()
    peers=[stem+'_'+part+'_entity' for part in ('left','right','long_idle')]
    actual=peers[0] if side=='left' else peers[1]
    others=set(peers)-{actual}
    if any(('entity',p) not in graph.index for p in peers):return
    if not hasattr(graph,'_pose_owners'):
        graph._pose_owners={}
        for (kind,symbol),items in graph.index.items():
            if kind!='entity':continue
            for item in items:
                links=[edge for block in fields(item['node']['value'],'attach') if isinstance(block,list)
                       for edge in attachment_edges(block)]
                for _,node,target in links:
                    if target and '_rifle_' in target:
                        graph._pose_owners.setdefault(target,[]).append((symbol,item,node,links))
    try:
        poses=[graph.definition('entity',p) for p in peers]
        meshes={scalar(d['node']['value'],'pdxmesh') for d in poses}
        if len(meshes)!=1 or not next(iter(meshes)) or len({d['path'] for d in poses})!=1:return
        found=False
        for symbol,item,node,links in graph._pose_owners.get(name,()):
            if graph.definition('entity',symbol)['node'] is not item['node']:continue
            if node.casefold()!=side+'_hand_node' or not others.issubset({t for _,_,t in links}):return
            found=True
        if found:return graph.definition('entity',actual)
    except (ValueError,OSError):
        return


def unique_complete(graph,name,choices):
    """Keep the only complete source variant when every rival has a missing symbol.
    Isolate both caches. Another ambiguous branch or cycle cannot break a tie.
    """
    from hio4_source_graph import SourceGraph
    if (getattr(graph,'_trial',False) or not getattr(graph,'roots',None)
            or choices[0]['layer']!=len(graph.roots)-1 or any(x.get('alternatives') for x in choices)):
        return
    # Two bare name-to-mesh declarations are an unresolved collision even
    # if one mesh is currently offline. Require an actual unit chain.
    if not any(n['key'] in ('clone','state','attach') for item in choices for n in item['node']['value']):
        return
    viable=[]
    for item in choices:
        trial=object.__new__(SourceGraph)
        trial.__dict__.update(vars(graph))
        trial._trial=True
        trial.cache={}
        trial.file_cache={}
        trial.definition_cache={('entity',name):item}
        trial.resolution_notes=[]
        try:
            if not scalar(trial.effective_view('entity',name)['nodes'],'pdxmesh'):return
            result=trial.resolve(dict(entity=name),reference_only=True,include_declarations=False)
            errors=result['unresolved']
        except ValueError as exc:
            errors=[str(exc)]
        if not errors:
            if not any(f['relative'].lower().endswith('.mesh') for f in result['files']):return
            viable.append(item)
        elif not errors[0].startswith(('Missing definition:','Missing file:')):return
    if len(viable)==1:return viable[0]


def reviewed_resource(graph,kind,name,choices):
    """Re-use a review only on the recorded source and evidence files."""
    import json
    from pathlib import Path
    from hio4_source_graph import file_digest,file_stamp
    if not getattr(graph,'roots',None):return
    if not hasattr(graph,'_resource_reviews'):
        path=Path(__file__).resolve().parents[1]/'shared/resource_reviews.json'
        graph._resource_reviews=json.loads(path.read_text('utf8')) if path.is_file() else {}
    review=graph._resource_reviews.get(kind+' '+name)
    if not review:return
    records=choices or graph.index.get((kind,review['target']),())
    if not records:return
    if not choices:
        rank=max(r['layer'] for r in records)
        records=[r for r in records if r['layer']==rank]
    if sorted([r['relative'],r['node']['line']] for r in records)!=review['sites']:return
    for key,expected in review['files'].items():
        file=graph.files.get(key)
        if (not file or file.get('alternatives') or
                file_digest(*file_stamp(file['path'])).hex()!=expected):return
    # A new consumer outside the reviewed sources can change the meaning
    # of a shared symbol. Do not replay a global choice in that case.
    for (category,_),items in graph.index.items():
        if category!='entity':continue
        for item in items:
            if item['relative'].lower() not in review['files'] and name in item['node']['code']:
                return
    selected=[r for r in records if [r['relative'],r['node']['line']]==review['selected']]
    if len(selected)==1:
        return selected[0]
