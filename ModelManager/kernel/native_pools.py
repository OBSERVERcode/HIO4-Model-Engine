"""Loss-checked conversion of complete graphic_db groups to the B native-pool interface."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json
import re
import tempfile

from hio4_source_scan import parse, TOKEN
from original_routes import pool_record, LISTS, WEIGHTS, SCOPES
from source_layers import project_files

FOLDER='gfx/interface/equipmentdesigner/graphic_db'
IDENT=r'[A-Za-z0-9_]{1,72}'
ASSET=r"[\w.+'-]+|gfx/[\w./+() '-]+\.(?i:dds|png|tga)"
FIELDS=(*WEIGHTS,*LISTS,'limit')


def records(nodes,scopes=(),equipment=()):
    for scope in nodes:
        tag=scope['key']
        if scopes and tag not in scopes:continue
        if not tag or scope['op']!='=' or not isinstance(scope['value'],list):
            raise ValueError(f"第 {scope['line']} 行作用域格式错误")
        for target in scope['value']:
            eq=target['key']
            if equipment and eq not in equipment:continue
            if not eq or target['op']!='=' or not isinstance(target['value'],list):
                raise ValueError(f"第 {target['line']} 行装备块格式错误")
            for p in target['value']:
                if p['key']!='pool' or p['op']!='=' or not isinstance(p['value'],list):
                    raise ValueError(f"第 {p['line']} 行装备层存在未知字段 {p['key']}")
                yield dict(pool_record(p),scope=tag,equipment=eq)


def b_line(row):
    scope=row['scope']
    if row.get('unsupported'):
        raise ValueError('未知或重复字段 '+','.join(row['unsupported']))
    if scope in SCOPES or re.fullmatch('FACTION_[A-Z][A-Z0-9]{2}',scope):
        target='作用域 = '+scope
    elif re.fullmatch('[A-Z][A-Z0-9]{2}',scope):
        target='国家 = '+scope
    else:raise ValueError('未知作用域 '+scope)
    if not re.fullmatch(IDENT,row['equipment']):raise ValueError('无法表达的装备键 '+row['equipment'])
    parts=[target,'装备 = '+row['equipment']]
    if 'sequence' in row:parts.append('保留重复 = 是')
    ordered=row.get('sequence') or [(k,row[k]) for k in FIELDS if k in row]
    if not any(k in ('models','icons') and v for k,v in ordered):parts.append('占位 = 是')
    for k,value in ordered:
        if k in LISTS:
            for token in value:
                if '..' in token or not re.fullmatch(ASSET if k in ('icons','models') else IDENT,token):
                    raise ValueError(f'{k} 不支持的标识 {token}')
            value='{ '+' '.join(json.dumps(x,ensure_ascii=False) if ' ' in x else x for x in value)+' }'
        elif k=='limit':
            value='{ '+value+' }'
        parts.append(k+' = '+value)
    return '原生池 = { '+' '.join(parts)+' }'


def scan(roots,*,scopes=(),equipment=(),source_only=False):
    """Read declared roots in low-to-high order. No automatic DLC activation."""
    shadowed=[]
    rows=[]
    errors=[]
    files=project_files(roots,(FOLDER,),'.txt',shadowed=shadowed)
    count=0
    for layer,relative,path in files:
        if source_only and layer!=len(roots)-1:continue
        count+=1
        try:
            data=parse(path.read_text('utf-8-sig'))
            for row in records(data,scopes,equipment):
                row.update(layer=layer,file=relative)
                rows.append(row)
                try:b_line(row)
                except ValueError as e:
                    errors.append(dict(layer=layer,file=relative,line=row['line'],error=str(e)))
        except (OSError,ValueError,RecursionError) as e:
            errors.append(dict(layer=layer,file=relative,error=str(e)))
    return dict(rows=rows,errors=errors,files=count,shadowed=shadowed)


def signature(rows):
    """Order matters within each scope/equipment pair. Preserve token order inside triggers."""
    result=defaultdict(list)
    for row in rows:
        if row.get('unsupported'):raise ValueError('回读出现未知字段')
        fields=[]
        for k,v in row.get('sequence') or [(k,row[k]) for k in FIELDS if k in row]:
            if k=='limit':
                v=[m[0] for m in TOKEN.finditer(v) if not m[0].isspace() and not m[0].startswith('#')]
            fields.append((k,v))
        result[row['scope'],row['equipment']].append(fields)
    return result


def summary(data):
    rows=data['rows']
    modes=Counter('mixed' if r.get('models') and r.get('icons') else
                  'models' if r.get('models') else 'icons' if r.get('icons') else 'empty' for r in rows)
    return dict(files=data['files'],shadowed=len(data['shadowed']),pools=len(rows),
                groups=len({(r['scope'],r['equipment']) for r in rows}),kinds=dict(modes),
                multi_model=sum(len(r.get('models',[]))>1 for r in rows),
                repeated=sum('sequence' in r for r in rows),
                errors=len(data['errors']))


def convert(data,output=None):
    """Return text usable directly in project.cross_native. Fail before writing on any loss."""
    from plugin_export import appearance
    from cross_language import render, DB
    if data['errors']:
        raise ValueError('存在未解析来源，未导出 '+str(data['errors'][:3]))
    if not data['rows']:raise ValueError('所选范围内未找到原生池')
    text='\n'.join(b_line(r) for r in data['rows'])+'\n'
    with tempfile.TemporaryDirectory() as folder:
        entry=Path(folder)/'equipment.txt'
        entry.write_text(text,encoding='utf8',newline='\n')
        plan=appearance.compile_input(entry,allow_cross=True)
    native=render(plan)[DB]
    before=signature(data['rows'])
    after=signature(records(parse(native)))
    if before!=after:
        diff=next(key for key in before.keys() | after.keys() if before.get(key)!=after.get(key))
        raise ValueError('B 回读差异，未导出 '+str(diff))
    if output is not None:
        out=Path(output)
        appearance.export(plan,out)
        (out/'equipment.txt').write_text(text,encoding='utf8',newline='\n')
        evidence=dict(summary=summary(data),shadowed=data['shadowed'],
                      sources=[{k:r[k] for k in ('scope','equipment','layer','file','line')} for r in data['rows']])
        (out/'origins.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding='utf8')
    return text


def query(q):
    """Read-only manager adapter. Caller explicitly decides whether to adopt the B text."""
    for key in ('dependency_roots','equipment','scopes','trace_models'):
        if not isinstance(q.get(key,[]),list) or any(not isinstance(s,str) or not s for s in q.get(key,[])):
            raise ValueError(key+' 需要字符串列表')
    roots=[*q.get('dependency_roots',[]),q['source_path']]
    data=scan(roots,scopes=q.get('scopes',[]),equipment=q.get('equipment',[]),
              source_only=q.get('source_only',False))
    result=dict(summary=summary(data),errors=data['errors'],shadowed=data['shadowed'])
    from local_review import pool_conflicts
    result['ai_review']=list(pool_conflicts(data['rows']))
    if q.get('trace_models'):
        # Exact declarations only. An empty list cannot establish a runtime fallback.
        hits={name:[] for name in q['trace_models']}
        for row in data['rows']:
            groups=row.get('sequence') or [('models',row.get('models',[]))]
            names={name for key,values in groups if key=='models' for name in values}
            for name in names.intersection(hits):
                hits[name].append(row)
        result['model_pools']=hits
    if q.get('include_input') and not data['errors'] and data['rows']:
        result['cross_native']=convert(data)
    if q.get('include_rows'):result['rows']=data['rows']
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('roots',nargs='+',type=Path,help='已启用的来源目录，按低到高排列')
    parser.add_argument('--scope',action='append',default=[])
    parser.add_argument('--equipment',action='append',default=[])
    parser.add_argument('--source-only',action='store_true')
    parser.add_argument('--out',type=Path,help='写入新的独立目录，默认仅校验')
    args=parser.parse_args()
    result=scan(args.roots,scopes=args.scope,equipment=args.equipment,source_only=args.source_only)
    print(json.dumps(summary(result),ensure_ascii=False))
    try:
        convert(result,args.out)
    except ValueError as e:
        parser.error(str(e))
    print('PASS 原生池 → B → graphic_db → 逐组回读')
