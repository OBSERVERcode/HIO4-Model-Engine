"""Read the actual 027F deliveries. Project each country before merging, as in workshop.hpp."""
from collections import defaultdict
from pathlib import Path
import json
import re


def read(path):
    return json.loads(path.read_text('utf-8-sig'))


def lines(path):
    return [line.split('\t') for line in path.read_text('utf8').splitlines() if line]


def read_work(result):
    folder=Path(result['path'])
    key=result['work_id']
    root=folder/'mod'/result.get('payload_name',key)
    from mod_export import metadata_dir
    h=metadata_dir(root)
    m=read(h/'manifest.json')
    stamp,*owners=lines(h/'owners.tsv')
    scoped=(h/'selection_scoped.tsv').is_file()
    header,*entries=lines(h/('selection_scoped.tsv' if scoped else 'selection.tsv'))
    if (m['id']!=result.get('protocol_id',key) or stamp!=[m['stamp']] or header[1]!=m['stamp'] or
        header[0]!=('F5E1' if scoped else 'B2F1') or int(header[5])!=len(entries)):
        raise ValueError('作品标识或筛选表不一致 '+key)
    eligible=set()
    keep=defaultdict(set)
    for op,*v in entries:
        if op=='E':eligible.add(v[0])
        if op=='K':keep[v[0],v[1]].add(v[2])
    loc={}
    for lang,folder_name in [('zh','simp_chinese'),('en','english')]:
        for path in (root/'localisation').rglob('*_l_'+folder_name+'.yml'):
            for k,value in re.findall(r'^ ([\w.-]+):\d* (".*")$',path.read_text('utf-8-sig'),re.M):
                loc.setdefault(k,{})[lang]=json.loads(value)
    from independent_assets import digest
    from utt_stages import native_production_title
    report=read(folder/'resource_map.json')
    external={k.casefold():v['sha256'] for k,v in report['physical_inputs'].items()}
    hashes={}
    cards=defaultdict(list)
    platforms={}
    stages={}
    for tag,profile in owners:
        for eq,family,_,alias,icon,weight,*_ in lines(h/(profile+'.tsv')):
            if alias not in m['models'] or alias not in keep[tag,eq]|keep['*',eq]:
                raise ValueError(f'{key} / {tag} / {eq} 未登记的联动卡 {alias}')
            platforms[tag,eq]=native_production_title(family,eq)
            cards[tag,eq].append(dict(work=key,alias=alias,parent=m['models'][alias],icon=icon,
                                      weight=int(weight),name=loc.get(alias[4:-7],{})))
        stage=h/('stages_'+profile+'.tsv')
        if stage.exists():
            for eq,a,b,_,_,icon in lines(stage):
                group=cards[tag,eq]
                if not all(-1<=int(i)<len(group) for i in (a,b)):
                    raise ValueError(f'{key} / {tag} / {eq} 默认型号索引越界')
                def pick(i):return group[int(i)]['alias'] if int(i)>=0 else '-'
                if icon!='-' and icon not in hashes:
                    hashes[icon]=digest(root/icon) if (root/icon).is_file() else external.get(icon.casefold())
                    if not hashes[icon]:raise ValueError(f'{key} / {tag} / {eq} 未找到生产图标 {icon}')
                stages[tag,eq]=dict(work=key,research=pick(a),production=pick(b),icon=icon,
                                    platform=platforms[tag,eq],digest=hashes.get(icon),
                                    title=m['production_titles'].get(tag+'/'+eq,m['production_titles'].get('*/'+eq,'')))
    plan=read(folder/'appearance.json')
    basic={'equipment','countries','model','priority','country_first','link','follow','protect','override_name','icon_priority','name_key'}
    conditional={r['equipment'] for r in plan['跨国']['deployments'] if set(r)-basic}
    conditional.update(r['equipment'] for r in plan['原生池'] if r.get('models'))
    info=dict(id=key,name=m['name'],revision=result['revision'],prefix=report['prefix'],
              defaults=m['provide_defaults'],standalone=result['standalone'],managed=result['managed'],
              native=result['native'],warnings=result['warnings'],scoped=scoped)
    return dict(info=info,root=root,report=report,loc=loc,profiles=dict(owners),cards=cards,stages=stages,
                aliases=set(m['models']),conditional=conditional,keep=keep,eligible=eligible if scoped else None,
                scope=header[2],host=header[3]=='1',official=header[4]=='1')


def resources(works):
    from asset_conflicts import check_peers
    from hio4_source_graph import SourceGraph
    issues=[]
    for w in works:
        root=w['root']
        data=w['report']
        graph=SourceGraph(root,[],asset_mode=True,physical_dependencies=True)
        materials={p.relative_to(root).as_posix() for p in (root/'gfx'/'models').rglob('*.dds')}
        for peer in works:
            if peer is w:continue
            try:
                if w['info']['prefix']==peer['info']['prefix']:raise ValueError('作品资源前缀重复 '+w['info']['prefix'])
                overlap=w['aliases']&peer['aliases']
                if overlap:raise ValueError('联动卡标识重复 '+min(overlap))
                check_peers(root,graph,data['physical_inputs'],[peer['root']],
                            labels=data['labels'].values(),materials=materials)
            except ValueError as exc:
                issues.append(dict(source=w['info']['id'],peer=peer['info']['id'],message=str(exc)))
    return issues


def projection(works,tag,eq):
    # The fallback applies to a missing profile, never a missing equipment within a profile.
    cards=[]
    stage=None
    order={}
    matches=[]
    exempt=[]
    for i,w in enumerate(works,1):
        key=w['info']['id']
        enabled=w['info']['defaults']
        order[key]=i if enabled else 0
        owner=tag if tag in w['profiles'] else '*'
        group=w['cards'].get((owner,eq),[])
        cards.extend(sorted(group,key=lambda c:-c['weight']))
        if enabled and group and (owner,eq) in w['stages']:
            stage=w['stages'][owner,eq]
        if w['eligible'] is not None and eq not in w['eligible']:exempt.append(key)
        if w['scope']=='all' or w['keep'].get((tag,eq)) or w['keep'].get(('*',eq)):matches.append(w)
    # The selector compares registered parents within one equipment only.
    # For equal priority the visible native order wins, so flag ties for review.
    chosen={}
    for c in cards:
        old=chosen.get(c['parent'])
        if not old or order[c['work']]>order[old['work']]:chosen[c['parent']]=c
    visible=sorted(chosen.values(),key=lambda c:(order[c['work']],c['weight']),reverse=True)
    first=visible[0] if visible and order[visible[0]['work']] else None
    filters={k:[w['info']['id'] for w in matches if w[k]] if not exempt else [] for k in ('host','official')}
    return dict(default=first['alias'] if first else '-',stage=stage,visible=len(visible),
                merged=len(cards)-len(visible),filters=filters,exempt=exempt,
                tied=bool(first and len(visible)>1 and first['work']==visible[1]['work']
                          and first['weight']==visible[1]['weight']))


def compare(works,technologies=None):
    if len(works)<2:raise ValueError('联合检查至少需要两个作品')
    ids=[w['info']['id'] for w in works]
    if len(set(ids))!=len(ids):raise ValueError('作品 ID 重复，后加载的作品会替代前一个作品')
    conflicts=resources(works)
    names=defaultdict(dict)
    for w in works:
        for k,v in w['loc'].items():names[k][w['info']['id']]=v
    different={k:v for k,v in names.items() if len(v)>1 and any(
        len({t[lang] for t in v.values() if lang in t})>1 for lang in ('zh','en'))}
    tags=sorted({tag for w in works for tag in w['profiles']})
    rows=[]
    for tag in tags:
        equipment=set()
        for w in works:
            owner=tag if tag in w['profiles'] else '*'
            equipment.update(eq for t,eq in w['cards'] if t==owner)
            equipment.update(eq for t,eq in w['keep'] if t in ('*',tag))
        for eq in sorted(equipment):
            group=[c for w in works for c in w['cards'].get((tag if tag in w['profiles'] else '*',eq),[])]
            sources=[w['info']['id'] for w in works if w['keep'].get((tag,eq)) or w['keep'].get(('*',eq))]
            if not sources and not group:continue
            a=projection(works,tag,eq)
            b=projection(works[::-1],tag,eq)
            tech=(technologies or {}).get(eq,'')
            keys={eq,tech}
            for result in (a,b):
                if result['stage']:keys.add(result['stage']['title'])
            titles={k:names[k] for k in sorted(keys) if k and k in names}
            icons=[(view['stage'] or {}).get('digest') for view in (a,b)]
            icon_status='missing' if not any(icons) else 'same' if icons[0]==icons[1] else 'different'
            rows.append(dict(iconStatus=icon_status,tag=tag,eq=eq,tech=tech,cards=group,works=sources,forward=a,reverse=b,titles=titles,
                             changed=a['default']!=b['default'] or a['stage']!=b['stage'],
                             conditional=any(eq in w['conditional'] for w in works),
                             nameConflict=bool(keys & different.keys())))
    return dict(works=[w['info'] for w in works],rows=rows,conflicts=conflicts,names=different,
                shared=sum(len(r['works'])>1 for r in rows),changed=sum(r['changed'] for r in rows),
                merged=sum(r['forward']['merged'] for r in rows),commonNames=sum(len(v)>1 for v in names.values()))
