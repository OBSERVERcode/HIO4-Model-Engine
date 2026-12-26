"""Append saved model data in one revision. Source databases and Mod trees are read-only."""
from contextlib import closing
from pathlib import Path
from collections import defaultdict
import os
from hio4_core import IDS,new_uid,load,save,calculate_numbers
from hio4_host_profiles import host,effective_routes
from project_library import candidates,token,read_only,summary


def read_source(path,key):
    with closing(read_only(path)) as db:
        db.execute('BEGIN')
        if not summary(db) or db.execute('PRAGMA quick_check').fetchone()!=('ok',):
            raise ValueError('来源项目不可用，请先保存扫描结果到模型管理项目')
        data=load(db)
        return data


def apply(main,incoming):
    """Preserve target rules. Only import live rows with their own referenced collections."""
    source=incoming['project']
    project=main['project']
    origin=source['project_uid']
    lookup={c['country_uid']:c['source_tag'] for c in incoming['countries']}
    countries={c['source_tag']:c['country_uid'] for c in main['countries']}
    tags={c['country_uid']:c['source_tag'] for c in main['countries']}
    axes=defaultdict(list)
    for route in effective_routes(main):axes[route['archetype']].append(route)
    src_routes={r['route_uid']:r.get('archetype') for r in incoming['routes']}
    remap={k:countries[v] for k,v in lookup.items() if v in countries}
    for uid,role in src_routes.items():
        rows=axes.get(role,[])
        exact=next((r for r in rows if r['route_uid']==uid),None)
        remap[uid]=exact['route_uid'] if exact else rows[0]['route_uid'] if len(rows)==1 else ''
    owners={f['family_uid']:lookup.get(f['country_uid']) for f in incoming['families'] if not f.get('deleted')}
    # A saved custom source tag may not be registered in a new target.
    active={m['family_uid'] for m in incoming['models'] if not m.get('deleted')}
    occupied={c['range_start'] for c in main['countries']}
    needed={owners[fid] for fid in active if fid in owners}
    needed.update(d.get('game_tag') for d in incoming['deployments'] if not d.get('deleted'))
    known={c['tag'] for c in project.get('custom_countries',[])}
    for c in source.get('custom_countries',[]):
        if c['tag'] in needed and c['tag'] not in known:
            project.setdefault('custom_countries',[]).append(dict(c))
            known.add(c['tag'])
    for c in incoming['countries']:
        tag=c['source_tag']
        if tag in countries or tag not in needed:continue
        start=c['range_start']
        if start in occupied:start=max(occupied,default=0)+1000
        occupied.add(start)
        uid=new_uid()
        main['countries'].append(dict(c,country_uid=uid,range_start=start,range_end=start+999))
        remap[c['country_uid']]=countries[tag]=uid
        tags[uid]=tag
    existing={f['family_uid']:tags[f['country_uid']] for f in main['families']}
    def identity(m,tag):
        recipe=m.get('source_recipe') or {}
        if recipe.get('entity') and recipe.get('source_path'):
            return (tag,os.path.normcase(str(Path(recipe['source_path']))),recipe['entity'],m.get('source_mesh_override') or '',
                    str(m.get('manual_icon') or ''),str(m.get('original_choices') or ''),m.get('name_en'),m.get('name_zh'))
    seen={}
    matches={}
    entities=defaultdict(set)
    for m in main['models']:
        if m.get('deleted'):continue
        seen[m['model_uid']]=m
        if m.get('copied_from'):seen[m['copied_from']]=m
        if k:=identity(m,existing[m['family_uid']]):matches[k]=m
        recipe=m.get('source_recipe') or {}
        if recipe.get('entity'):entities[recipe['entity']].add(recipe.get('source_path'))
    models=[]
    collisions=set()
    repeated=0
    for m in incoming['models']:
        if m.get('deleted') or m['family_uid'] not in owners:continue
        tag=owners[m['family_uid']]
        if tag not in countries:raise ValueError('请先向目标项目添加来源国 '+str(tag))
        uid=m['model_uid']
        ref=m.get('copied_from') or origin+'/'+uid
        old=seen.get(ref) or seen.get(uid) or matches.get(identity(m,tag))
        if old:
            remap[uid]=old['model_uid']
            repeated+=1
            continue
        recipe=m.get('source_recipe') or {}
        if recipe.get('entity') in entities and recipe.get('source_path') not in entities[recipe['entity']]:
            collisions.add(recipe['entity'])
        m['copied_from']=ref
        models.append(m)
    live={m['model_uid'] for m in models}
    fam={m['family_uid'] for m in models}
    ds=[r for r in incoming['deployments'] if r['model_uid'] in live and not r.get('deleted')]
    icons=[r for r in incoming['icons'] if not r.get('deleted') and
           (r.get('model_uid') in live or (not r.get('model_uid') and r.get('family_uid') in fam))]
    app={m.get('appearance_uid') for m in models}
    while True:
        old=len(app)
        app.update(a.get('inherits_uid') for a in incoming['appearances'] if a['appearance_uid'] in app)
        if old==len(app):break
    selected=dict(models=models,deployments=ds,icons=icons,
                  families=[f for f in incoming['families'] if f['family_uid'] in fam],
                  appearances=[a for a in incoming['appearances'] if a['appearance_uid'] in app],
                  attachments=[a for a in incoming['attachments'] if a.get('appearance_uid') in app])
    src={r.get('source_uid') for k in selected for r in selected[k]}-{None,''}
    selected.update(sources=[r for r in incoming['sources'] if r['source_uid'] in src],
                    resources=[r for r in incoming['resources'] if r['source_uid'] in src])
    for k,rows in selected.items():
        for r in rows:remap[r[IDS[k]]]=new_uid()
    def translate(x):
        if isinstance(x,dict):return {remap.get(k,k):translate(v) for k,v in x.items()}
        if isinstance(x,list):return [translate(v) for v in x]
        return remap.get(x,x) if isinstance(x,str) else x
    from hio4_host_profiles import carry_roles
    carry_roles(source,project,models+selected['families'])
    other=host(project)!=host(source)
    unresolved=0
    base={m['family_uid']:m for m in models if m.get('is_base')}
    for f in selected['families']:
        if f['family_uid'] not in base:
            raise ValueError('来源家族的基础型号已合并，新增改型请在目标家族单独处理')
        f['sort_mode']=next((g.get('sort_mode','auto') for g in main['families'] if g['country_uid']==remap[f['country_uid']] and
                            g['major_class']==f['major_class'] and g['subrange']==f['subrange']),'auto')
        if not (f.get('reality_role') or base[f['family_uid']].get('reality_role')) and not remap.get(base[f['family_uid']].get('route_uid')):
            f.update(major_class='X',subrange='pending',awaiting_position=True)
    for m in models:
        m.pop('technical_ident',None)
        m.pop('technical_stem',None)
        role=m.get('reality_role') or base[m['family_uid']].get('reality_role')
        if not role:unresolved+=1
        if not remap.get(m.get('route_uid')):
            m.update(route_uid='',route_uids=[])
            if not role:m.update(enabled=False,pending_unclassified=True)
        else:
            m['route_uids']=[u for u in m.get('route_uids',[]) if remap.get(u)]
        if other:
            m.pop('registration_record',None)
            # Tech choices already carry a host key and must survive a return trip.
            m.pop('cross_rules',None)
    if other:
        for d in ds:
            # Never apply another host's native rule directly.
            d.pop('cross',None)
    from hio4_numbering import ranges
    available=ranges(main)
    families={f['family_uid']:f for f in selected['families']}
    used=defaultdict(int)
    for f in main['families']:
        if f.get('numbering_member',True) and not f.get('deleted'):
            used[f['country_uid'],f['major_class'],f['subrange']]+=1
    for f in families.values():
        major,sub=f['major_class'],f['subrange']
        group=remap[f['country_uid']],major,sub
        lo,hi=available.get(major,{}).get(sub,(0,-1))
        f['numbering_member']=bool(f.get('numbering_member',True) and major!='X' and used[group]<(hi-lo+1)//10)
        if f['numbering_member']:used[group]+=1
    for m in models:
        m['numbering_member']=bool(m.get('numbering_member',True) and families[m['family_uid']]['numbering_member'] and (m.get('reality_role') or m.get('route_uid')))
    for k,rows in selected.items():main[k].extend(translate(rows))
    return dict(source=source['name'],added=len(live),duplicates=repeated,unclassified=unresolved,
                unnumbered=sum(not m['numbering_member'] for m in models),icons=len(icons),deployments=len(ds),changed_host=other,conflicts=sorted(collisions))


def merge(db,main,q,root,excluded):
    if main['project'].get('project_kind')=='batch':raise ValueError('请选择目标模型项目')
    dest=Path(db.execute('PRAGMA database_list').fetchone()[2]).resolve()
    if q.get('importOwner'):dest=Path(q['importOwner']).resolve()
    keys=q.get('keys')
    if not isinstance(keys,list) or not keys or len(set(keys))!=len(keys):raise ValueError('请选择不同的来源项目')
    files={}
    for p in candidates(root,set(excluded)):
        if p.resolve()==dest:continue
        try:files[token(root,p)]=p
        except (OSError,ValueError):continue
    report=[]
    before=calculate_numbers(main)
    original={m['model_uid'] for m in main['models'] if not m.get('deleted')}
    for key in keys:
        if key not in files:raise ValueError('来源项目已变化，请刷新项目列表')
        incoming=read_source(files[key],key)
        if q.get('choices') or q.get('model_uid') is not None:
            if len(keys)!=1:raise ValueError('请选择一个来源项目')
            rows=[m for m in incoming['models'] if not m.get('deleted')]
            if q.get('choices'):
                return dict(items=[{field:m.get(field,'') for field in ('model_uid','name_en','name_zh','author','is_base')} for m in rows])
            rows=[m for m in rows if m['model_uid']==q['model_uid']]
            if len(rows)!=1:raise ValueError('请选择一个型号')
            m=rows[0]
            if not m.get('is_base'):
                m.update(is_base=True,variant_suffix='',variant_suffix_zh='')
                f=next(f for f in incoming['families'] if f['family_uid']==m['family_uid'])
                f.update(name_en=m['name_en'],name_zh=m.get('name_zh',''),series_family_label=m.get('name_zh') or m['name_en'])
            incoming['models']=rows
            incoming['deployments']=[d for d in incoming['deployments'] if d['model_uid']==m['model_uid']]
        report.append(apply(main,incoming))
    for key in keys:
        if token(root,files[key])!=key:raise ValueError('来源已另存或更新，请重新选择项目')
    commit=q.get('commit') is True
    if not any(row['added'] for row in report):
        return dict(reports=report,added=0,renumbered=0)
    draft=save(db,main,'添加现有项目数据',q['revision'],preview=not commit)
    after=calculate_numbers(draft)
    ids=[m['model_uid'] for m in draft['models'] if not m.get('deleted') and m['model_uid'] not in original]
    return dict(reports=report,added=len(ids),renumbered=sum(after.get(uid)!=v for uid,v in before.items()),
                **({'model_ids':ids} if q.get('importOwner') else {}))
