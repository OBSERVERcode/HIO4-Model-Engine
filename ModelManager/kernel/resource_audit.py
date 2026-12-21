"""Local static inventory. No project mutations or external review."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

from hio4_source_graph import SourceGraph
from hio4_source_catalog import catalog_source
from original_routes import describe, translated
from scan_relations import enrich, icon_options
from unified_scan import registry
from native_pools import scan
from hio4_source_icons import resolve_designer_icon
from hio4_source_scan import scalar
from variant_sources import query as variants
from local_review import pool_conflicts, label_disputes


def label_report(out,names):
    import ast
    from audit_report import rows
    flags=Counter(key for r in rows(out,'routes') if r['conflicts']
                  for key in ast.literal_eval(r['conflicts']))
    with (out/'labels.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['key','mentions','language','status','disputed_keys','site'])
        for key,n in flags.most_common():
            for lang,labels in names.items():
                disputes=list(label_disputes(labels,key))
                status=('同层多值待核' if disputes else '未见键' if key not in labels else
                        '已展开' if translated(labels,key) else '空值、动态文本或引用未解')
                w.writerow([key,n,lang,status,disputes,labels.sites.get(key)])


def audit(root, deps, out):
    out.mkdir(parents=True,exist_ok=True)
    g=SourceGraph(root,deps,asset_mode=True)
    rank=len(deps)
    cat=catalog_source(dict(source_path=str(root),trace_relationships=True,reference_only=True),graph=g)
    cards,names=registry(root,deps,g.errors)
    _,lookup=icon_options(g,[])
    counts=Counter()
    linked=set()
    kinds=Counter()
    reasons=Counter()
    tokens=set()
    def local(kind):
        return {key for (typ,key),defs in g.index.items() if typ==kind and any(d['layer']==rank for d in defs)}
    images={p for p,f in g.files.items() if f['layer']==rank and p.endswith(('.dds','.png','.tga'))}
    meshes={p for p,f in g.files.items() if f['layer']==rank and p.endswith('.mesh')}
    counts.update(images=len(images),meshes=len(meshes),entities=len(g.primary_entities),sprites=len(local('spritetype')))
    with (out/'sprites.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['sprite','path','layer','issue'])
        for key in sorted(local('spritetype')):
            try:
                d=g.definition('spritetype',key)
                texture=scalar(d['node']['value'],'texturefile')
                if not texture:raise ValueError('无静态贴图')
                info=g.file(texture,d['relative'])
                counts['sprite_files']+=1
                w.writerow([key,info['relative'],info['layer'],''])
            except (ValueError,KeyError,OSError) as exc:
                w.writerow([key,'','',str(exc)])
    with (out/'models.csv').open('w',encoding='utf-8-sig',newline='') as f, (out/'routes.csv').open('w',encoding='utf-8-sig',newline='') as h:
        model=csv.writer(f)
        route=csv.writer(h)
        model.writerow(['entity','local','category','status','mesh','entries','issues'])
        route.writerow(['entity','equipment','scope','kind','file','line','evidence','icon','dds','english','zh','conflicts'])
        for item in cat['rows']:
            name=item['entity']
            own=name in g.primary_entities
            enrich(item,names,lookup)
            describe(item,names,lookup,g)
            links=item['memberships']
            entries=Counter(e.get('kind','graphic_db.models') for e in links)
            kinds.update(entries)
            model.writerow([name,own,item['category'],item['status'],item['pdxmesh'],dict(entries),item['issues']])
            if own:
                counts['visited']+=1
                counts['resolved']+=item['status']=='resolved'
                counts[item['category']]+=1
                counts['with_route']+=bool(item['original_routes'])
                counts['with_dds']+=any(r.get('dds') for r in item['original_routes'])
            for r in item['original_routes']:
                e=links[r['index']]
                counts['routes']+=1
                for lang in ('en','zh'):
                    counts[lang+'_'+r.get(lang,{}).get('level','缺失或未解')]+=1
                if r.get('icon'):tokens.add(r['icon'])
                if r.get('dds'):
                    counts['dds']+=1
                    counts['dds_'+r['evidence']]+=1
                    linked.add(r['dds'].lower())
                    counts['managed']+=r['managed']
                else:
                    reasons['图标未解' if r.get('icon') else '同权候选' if e.get('weight_hint') else
                            '组内无唯一配对' if e.get('pool',{}).get('icons') else '未指定单图']+=1
                route.writerow([name,r['equipment'],r['scope'],r['kind'],e.get('file'),e.get('line'),r['evidence'],
                                r.get('icon'),r.get('dds'),r.get('en'),r.get('zh'),r.get('conflicts')])
    label_report(out,names)
    pools=scan([*deps,root],source_only=True)
    presets=variants(dict(source_path=str(root),dependency_roots=list(map(str,deps)),source_only=True,include_rows=True))
    for row in presets['rows']:
        for group in [row,*row['options']]:
            tokens.update(a['value'] for a in group['resources'] if a['key']=='icon')
    counts['presets']=len(presets['rows'])
    conflicts=presets['ai_review']+list(pool_conflicts(pools['rows']))
    (out/'conflicts.json').write_text(json.dumps(conflicts,ensure_ascii=False,indent=2),'utf8')
    counts['pool_preset_conflicts']=len(conflicts)
    for row in pools['rows']:
        for key,values in row.get('sequence') or row.items():
            if key=='icons':tokens.update(values)
    tokens.update(c['icon'] for group in cards.values() for c in group)
    counts.update(cards=sum(map(len,cards.values())),pools=len(pools['rows']),tokens=len(tokens),linked_images=len(images&linked))
    with (out/'icons.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['token','path','layer','issue'])
        for token in sorted(tokens):
            info=lookup(token)
            if info:
                counts['valid_icons']+=1
                w.writerow([token,info['icon_path'],info['icon_layer'],''])
            else:
                try:
                    resolve_designer_icon(g,token)
                    issue='DDS 文件头或读取失败'
                except (ValueError,OSError,KeyError) as exc:
                    issue=str(exc)
                w.writerow([token,'','',issue])
    errors={k:cat[k] for k in ('diagnostics','parse_errors','invalid_tokens')}
    errors['pools']=pools['errors']
    errors['presets']=presets['issues']
    (out/'errors.json').write_text(json.dumps(errors,ensure_ascii=False,default=str),'utf8')
    result=dict(counts=counts,kinds=kinds,reasons=reasons,errors={k:len(v) for k,v in errors.items()})
    (out/'summary.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    from audit_entries import inventory
    from audit_report import summarize
    inventory(g,out)
    return summarize(out)


if __name__=='__main__':
    game,mods,target=map(Path,sys.argv[1:4])
    from hio4_host_profiles import EXTENDED
    sources={'原版':'','UTT':'3413890094','KR':'1521695605','千禧黎明':'2777392649'}
    labels=sys.argv[4:] or list(sources)
    sources.update({k:v['workshop'] for k,v in EXTENDED.items()})
    for label in labels:
        key=sources[label]
        print(label,flush=True)
        print(audit(mods/key if key else game,[game] if key else [],target/label)['counts'],flush=True)
    if not sys.argv[4:]:
        from audit_report import report
        report(target)
