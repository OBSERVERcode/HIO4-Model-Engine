"""Independent source-side evidence. Never promotes a script mention to an equipment link."""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from hio4_source_graph import SourceGraph
from hio4_source_scan import walk, parse, scalar
from variant_sources import designs

TYPES='网格注册 材质 实体 动画和挂接 单位精灵 装备直接 国家与文化 派生族 解锁 显式模型池 预设直绑 可选资源 模板覆盖 已有设计引用 列车 地图环境'.split()
USES={'equipment_variant','equipment_version','add_equipment_to_stockpile','add_equipment_production','create_unit'}
PATTERN=re.compile(r'\b(?:'+ '|'.join(sorted(USES)) +r'|create_equipment_variant|set_equipment_variant|override_model|enable_equipments|set_technology|graphical_culture|graphical_culture_2d|sub_units|duplicate_archetypes|equipments)\s*=',re.I)


def script_hits(nodes,rel):
    for row in designs(nodes,rel):
        for group in [row,*row['options']]:
            for a in group['resources']:
                if a['key']=='model':
                    yield (10 if group is row else 11),a['line'],a['value']
    for n in walk(nodes):
        key=(n['key'] or '').lower()
        v=n['value']
        if key in ('equipments','duplicate_archetypes','sub_units') and isinstance(v,list):
            for item in v:
                body=item['value']
                if not isinstance(body,list):continue
                for field in body:
                    k=field['key']
                    if key=='sub_units':
                        if k=='sprite':yield 4,field['line'],field['value']
                    elif k in ('model','sprite','visual_level'):yield 5,field['line'],field['value']
                    elif k in ('archetype','family','parent','alias','variant_name','derived_variant_name'):
                        yield 7,field['line'],item['key']
        elif key in ('graphical_culture','graphical_culture_2d'):yield 6,n['line'],v
        elif key in ('enable_equipments','set_technology'):yield 8,n['line'],key
        elif key=='override_model':yield 12,n['line'],v
        elif key in USES:yield 13,n['line'],key
        elif rel.startswith('gfx/train_gfx_database/') and key=='entity' and isinstance(v,str):yield 14,n['line'],v
        elif rel.startswith('map/') and key=='type' and isinstance(v,str):yield 15,n['line'],v


def inventory(g,out):
    root=g.roots[-1]
    rank=len(g.roots)-1
    counts=Counter(dict.fromkeys(TYPES,0))
    errors=[]
    with (out/'entries.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['kind','file','line','evidence','exact_entity'])
        def hit(i,rel,line,value):
            counts[TYPES[i]]+=1
            exact=('entity',value) in g.index if i in (9,10,11,12,14,15) and isinstance(value,str) else ''
            w.writerow([TYPES[i],rel,line,value if isinstance(value,str) else 'block',exact])
        for (kind,key),defs in g.index.items():
            if kind not in ('entity','pdxmesh','animation'):continue
            for d in defs:
                if d['layer']!=rank:continue
                n=d['node']
                hit({'entity':2,'pdxmesh':0,'animation':3}[kind],d['relative'],n['line'],key)
                for child in walk(n['value']):
                    if child['key'] in ('meshsettings','attach','state','locator'):
                        hit(1 if child['key']=='meshsettings' else 3,d['relative'],child['line'],key)
        from native_pools import scan
        for row in scan(g.roots,source_only=True)['rows']:
            for key,values in row.get('sequence') or row.items():
                if key=='models':
                    for name in values:hit(9,row['file'],row['line'],name)
        for folder in ('common','history','events','gfx/train_gfx_database','map'):
            paths=[root/folder/'ambient_object.txt'] if folder=='map' else sorted((root/folder).rglob('*.txt'))
            for path in paths:
                if not path.is_file():continue
                rel=path.relative_to(root).as_posix()
                try:
                    text=path.read_text('utf-8-sig')
                    if folder in ('common','history','events') and not PATTERN.search(text):continue
                    for args in script_hits(parse(text),rel):hit(args[0],rel,*args[1:])
                except (OSError,ValueError,RecursionError) as exc:errors.append([rel,str(exc)])
    (out/'entry_errors.json').write_text(json.dumps(errors,ensure_ascii=False),'utf8')
    with (out/'files.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        w.writerow(['path','package'])
        for p,d in sorted(g.files.items()):
            if d['layer']==rank and p.endswith(('.mesh','.dds','.tga','.png','.anim','.bmp','.jpg')):
                w.writerow([d['relative'],Path(d.get('content_package','')).name])
    result=dict(entries=counts,errors=len(errors))
    (out/'entries.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8')
    return result


if __name__=='__main__':
    game,mods,target=map(Path,sys.argv[1:4])
    for label,key in [('原版',''),('UTT','3413890094'),('KR','1521695605'),('千禧黎明','2777392649')]:
        if sys.argv[4:] and label not in sys.argv[4:]:continue
        out=target/label
        out.mkdir(parents=True,exist_ok=True)
        g=SourceGraph(mods/key if key else game,[game] if key else [],asset_mode=True)
        print(label,inventory(g,out),flush=True)
        del g
