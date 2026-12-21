"""Compare resolved mesh bytes and effective PDX material slots. Incomplete graphs never merge."""
from collections import defaultdict,Counter
from pathlib import Path
from functools import lru_cache
import hashlib,json,re
from hio4_preview_graph import PreviewGraph,scalar
from hio4_asset_resources import mesh_images,overridden_images,TEXTURE_FIELDS
from hio4_source_scan import walk
from hio4_source_graph import game_resource_path

def inspect_catalog(state,utt=None,game=None):
    roots={'@utt':utt,'@game':game}
    graphs={}
    @lru_cache(None)
    def digest(p):
        with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    @lru_cache(None)
    def index(root):
        names=defaultdict(list)
        for f in (root/'gfx').rglob('*'):
            if f.suffix.lower() in ('.dds','.tga','.png','.jpg','.jpeg') and not f.is_symlink():names[f.name.lower()].append(f)
        return names
    def resolve(raw,context,paths):
        raw,absolute=game_resource_path(raw)
        for root in paths:
            for path in ([root/Path(context).parent/raw] if not absolute else [])+[root/raw]:
                if path.is_file() and path.resolve().is_relative_to(root.resolve()):return path
        if '/' not in raw:
            for root in paths:
                possible=[p for p in index(root).get(raw.lower(),[]) if p.resolve().is_relative_to(root.resolve())]
                if possible and len({digest(p) for p in possible})==1:return possible[0]
        raise ValueError('missing or ambiguous '+raw)
    @lru_cache(None)
    def inspect(paths,entity,override,physical):
        if physical:
            model={'path':str(paths[0]/physical),'relative':physical}
            mesh=physical
            en=data={'nodes':[]}
        else:
            if paths not in graphs:graphs[paths]=PreviewGraph(paths[0],paths[1:])
            graph=graphs[paths]
            en=graph.effective_view('entity',entity)
            mesh=override or scalar(en['nodes'],'pdxmesh')
            data=graph.effective_view('pdxmesh',mesh)
            model=graph.file(scalar(data['nodes'],'file'),data['relative'])
        p=Path(model['path'])
        if not any(p.resolve().is_relative_to(root) for root in paths):raise ValueError('Mesh outside source')
        material,slots=mesh_images(p,p.stat().st_size,p.stat().st_mtime_ns)
        settings=[n['value'] for n in data['nodes'] if (n['key'] or '').lower()=='meshsettings' and isinstance(n['value'],list)]
        ignore=overridden_images(slots,settings)
        images=[(str(slot),ch or '',raw) for slot,ch,raw in material if (slot,ch) not in ignore]
        extra=[]
        for slot in settings:
            name=scalar(slot,'name')
            idx=scalar(slot,'index')
            matches=[x for x in slots if (not name or name==x[0]) and (idx is None or str(x[1])==idx)]
            key=str(matches[0]) if len(matches)==1 else str((name,idx))
            for n in slot:
                field=(n['key'] or '').lower()
                if field in TEXTURE_FIELDS:images.append((key,field,n['value']))
                elif field not in ('name','index'):extra.append((key,field,n['value']))
        files=[];missing=[]
        for slot,ch,raw in images:
            try:
                f=resolve(raw,model['relative'],paths)
                files.append([slot,ch,digest(f),f.name])
            except ValueError:missing.append((slot,ch,raw))
        accessories=[n['code'] for n in en['nodes'] if n['key']=='attach']
        # Repeated declarations on a slot can be order-dependent.
        if len(set((x[0],x[1]) for x in files))!=len(files):extra.append([x[:3] for x in files])
        signature=[digest(p),sorted(x[:3] for x in files),extra,accessories,sorted(missing)]
        return dict(mesh=mesh,path=model['relative'],sha=digest(p),images=files,missing=missing,key=hashlib.sha256(json.dumps(signature,sort_keys=True).encode()).hexdigest())
    results={}
    sources={x['source_uid']:x for x in state.get('sources',[])}
    appearances={x['appearance_uid']:x for x in state.get('appearances',[])}
    for m in state['models']:
        if m.get('deleted'):continue
        try:
            appearance=appearances.get(m.get('appearance_uid'),{})
            recipe=m.get('source_recipe') or {}
            source=sources.get(appearance.get('source_uid'),{})
            root=recipe.get('source_path') or source.get('root_path')
            if not root:raise ValueError('No source root')
            deps=recipe.get('dependency_roots',[])
            paths=tuple(dict.fromkeys(Path(roots.get(q,q)).resolve() for q in [root,*deps] if q and roots.get(q,q)))
            if not paths or not paths[0].is_dir():raise ValueError('Source unavailable')
            entity=recipe.get('entity') or m.get('source_entity') or appearance.get('source_entity')
            physical=None
            if not entity:
                files=[x['relative_path'] for x in state.get('resources',[]) if x['source_uid']==source.get('source_uid') and x['relative_path'].lower().endswith('.mesh')]
                if len(files)!=1:raise ValueError('No unique mesh')
                physical=files[0]
            results[m['model_uid']]=inspect(paths,entity,m.get('source_mesh_override'),physical)
        except (ValueError,TypeError,KeyError,OSError,IndexError,RuntimeError) as e:
            results[m['model_uid']]={'error':str(e)}
    return results


def source_layout(state, *, include_links=True):
    """Metadata edits do not need an asset scan."""
    def rows(name,keys):
        return sorted([tuple(x.get(k) for k in keys.split()) for x in state.get(name,[]) if not x.get('deleted')],key=repr)
    links = ' route_uid route_uids tech_choices' if include_links else ''
    return (rows('models','model_uid family_uid appearance_uid source_recipe source_entity source_mesh_override recipient_tag'+links),
            rows('families','family_uid country_uid'),rows('deployments','model_uid game_tag'),
            rows('sources','source_uid root_path'),rows('appearances','appearance_uid source_uid source_entity'))


def reconcile_visuals(state,before=None,*,identities=None):
    if before is not None:
        # A different host can collapse several routes onto one. That must
        # never retire physical models from the shared catalog.
        def host(s):
            return (s['project'].get('model_import') or {}).get('host_kind','vanilla')
        same = host(before)==host(state)
        if source_layout(before,include_links=same)==source_layout(state,include_links=same):
            return {}
    old={m['model_uid'] for m in (before or {}).get('models',[])}
    appearances={a['appearance_uid']:a for a in state['appearances']}
    families={f['family_uid']:f for f in state['families']}
    protected={a.get('appearance_uid') for a in state.get('attachments',[])}
    protected.update(a.get('inherits_uid') for a in appearances.values())
    tags=defaultdict(set)
    for d in state['deployments']:
        if not d.get('deleted'):tags[d['model_uid']].add(d['game_tag'])
    # Explicit country assignments must survive visual deduplication.
    independent={d['model_uid'] for d in state['deployments'] if not d.get('deleted') and
                 (d.get('game_card') or d.get('tech_choices') or not d.get('enabled',True) or len(tags[d['model_uid']])>1)}
    candidates=[]
    for m in state['models']:
        # A root mesh alone cannot identify an authored assembly.
        if (m.get('source_recipe') or {}).get('scene'):continue
        if m['model_uid'] in independent:continue
        a=appearances.get(m.get('appearance_uid'))
        if not a or m.get('deleted') or a.get('deleted') or m.get('reuse_model_uid'):continue
        if a['appearance_uid'] in protected or any(a.get(k) for k in
            ('inherits_uid','texture_overrides','animation_overrides','mesh_override','attachment_uids')):continue
        if not m.get('route_uid') or m.get('family_uid') not in families:continue
        candidates.append(m)
    if len(candidates)<2:return {}
    if identities is None:identities=inspect_catalog({**state,'models':candidates})
    seen={};groups=defaultdict(list);retired=set()
    def rank(m):
        r=m.get('registration_record') or {}
        yr=r.get('UTT原年') or r.get('科技年') or m.get('first_service_year')
        return (not m.get('enabled'),int(yr) if str(yr).isdigit() else 9999,
                m['model_uid'] not in old,not m.get('is_base'),not m.get('preferred_default'),m['model_uid'])
    for m in sorted(candidates,key=rank):
        uid=m['model_uid']
        a=identities.get(uid,{})
        if not a.get('key') or not a.get('images') or a.get('missing') or a.get('error'):continue
        routes=frozenset([m['route_uid'],*(m.get('route_uids') or [])])
        f=families[m['family_uid']]
        target=frozenset(tags[uid] or [m.get('recipient_tag')])
        if not f.get('country_uid') or not all(target):continue
        # A manually assigned tier is part of the registration identity.
        pins=tuple(sorted((host,role,value) for host,items in (m.get('tech_choices') or {}).items()
                          for role,value in items.items() if value))
        card=m.get('source_inventory',{}).get('plugin_card') or {}
        registration=m.get('source_inventory',{}).get('model_key')
        groups[f['country_uid'],target,routes,a['key'],pins,card.get('entity'),registration].append(m)
        # Shared visual data must never replace a model's actual entity recipe.
        if m.get('source_recipe') and not appearances[m['appearance_uid']].get('resource_uids'):
            first=seen.setdefault(a['key'],m['appearance_uid'])
            if first!=m['appearance_uid']:
                retired.add(m['appearance_uid'])
                m['appearance_uid']=first
    removed={}
    family_moves={}
    for group in groups.values():
        keep,*duplicates=group
        for other in duplicates:
            gone=other['model_uid']
            removed[gone]=keep
            retired.add(other['appearance_uid'])
            if other.get('is_base') and other['family_uid']!=keep['family_uid']:
                family_moves[other['family_uid']]=keep['family_uid']
            history=keep.setdefault('merged_sources',[])
            if not any(item.get('uid')==gone for item in history):
                history.append(dict(uid=gone,entity=other.get('source_entity'),record=other.get('registration_record',{})))
            history.extend(other.get('merged_sources',[]))
            if other.get('preferred_default') and other.get('enabled') and keep.get('first_service_year')==other.get('first_service_year'):
                keep['preferred_default']=True
    state['models']=[m for m in state['models'] if m['model_uid'] not in removed]
    state['deployments']=[d for d in state['deployments'] if d['model_uid'] not in removed]
    touched={m['family_uid'] for m in candidates if m['model_uid'] in removed}
    for m in state['models']:
        if m.get('reuse_model_uid') in removed:m['reuse_model_uid']=removed[m['reuse_model_uid']]['model_uid']
    for fid in touched:
        members=[m for m in state['models'] if m['family_uid']==fid and not m.get('deleted')]
        if members and not any(m.get('is_base') for m in members):
            min(members,key=rank)['is_base']=True
    refs={m['family_uid'] for m in state['models']}
    dropped=touched-refs
    state['families']=[f for f in state['families'] if f['family_uid'] not in dropped]
    for icon in state['icons']:
        destination=removed.get(icon.get('model_uid'))
        if destination:
            icon.update(model_uid=destination['model_uid'],family_uid=destination['family_uid'])
        elif icon.get('family_uid') in dropped and icon['family_uid'] in family_moves:
            icon['family_uid']=family_moves[icon['family_uid']]
    used={m.get('appearance_uid') for m in state['models']}|protected
    state['appearances']=[a for a in state['appearances'] if a['appearance_uid'] not in retired-used]
    return {uid:keep['model_uid'] for uid,keep in removed.items()}

