"""Conflict-only handoff. No network, model client, automatic decisions or project writes."""
from decimal import Decimal
import hashlib
import re

from hio4_source_scan import scalar,parse,walk
from source_layers import project_files


def conflict(field,target,candidates):
    # One exclusive slot, at least two distinct values. Empty/missing evidence is not a vote.
    values={}
    for candidate in candidates:
        v=candidate['value']
        if not v or not v.strip():continue
        normalized=v
        if field in ('weight','models_weight','icons_weight'):normalized=Decimal(v)
        elif field in ('texturefile','icon') and v.lower().startswith(('gfx/','gfx\\')):
            normalized=v.replace('\\','/').casefold()
        values.setdefault(normalized,candidate)
    if len(values)>1:
        return dict(field=field,target=target,candidates=list(values.values()))


def variant_conflicts(rows):
    for row in rows:
        if row['recovered'] or row['context'].get('tooltip'):continue
        for option in [row,*row['options']]:
            target={k:row[k] for k in ('file','layer','line','equipment','country','source_name')}
            for k in ('date','focus','event','effect'):
                if k in row['context']:target[k]=row['context'][k]
            for k in ('group','option'):
                if k in option:target[k]=option[k]
            for key in ('icon','model'):
                pair=conflict(key,target,[dict(value=a['value'],line=a['line']) for a in option['resources']
                                          if a['key']==key])
                if pair:yield pair


def check_icons(pairs,roots,issues):
    """Resolve competing sprite/direct icon tokens only. No full texture scan on clean projects."""
    icons=[p for p in pairs if p['field'] in ('icon','texturefile')]
    if not icons:return pairs
    keys={c['value'] for p in icons for c in p['candidates'] if c['value'].startswith('GFX_')}
    sprites={}
    if keys:
        for layer,rel,path in project_files(roots,('interface','gfx'),'.gfx'):
            try:
                text=path.read_text('utf-8-sig')
                if not any(k in text for k in keys):continue
                for n in walk(parse(text)):
                    if (n['key'] or '').lower()!='spritetype' or not isinstance(n['value'],list):continue
                    name=scalar(n['value'],'name')
                    if name not in keys:continue
                    sprites.setdefault(name,[]).append(dict(layer=layer,file=rel,line=n['line'],
                        texture=scalar(n['value'],'texturefile'),frames=scalar(n['value'],'noOfFrames')))
            except (OSError,ValueError,RecursionError) as exc:
                issues.append(dict(file=rel,layer=layer,error=str(exc)))
    files={rel.casefold():(rel,path) for _,rel,path in project_files(roots,('gfx/interface',),'.dds')}
    result=[p for p in pairs if p['field'] not in ('icon','texturefile')]
    cache={}
    for pair in icons:
        distinct={}
        resolved=0
        for c in pair['candidates']:
            token=c['value']
            if token in keys:
                definitions=sprites.get(token,[])
                layer=max((d['layer'] for d in definitions),default=-1)
                active=[d for d in definitions if d['layer']==layer]
                if len({d['texture'] for d in active})!=1 or any(d['frames'] not in (None,'1') for d in active):continue
                token=active[0]['texture']
                c['sprite']=active[0]
            entry=files.get((token or '').replace('\\','/').casefold())
            if not entry:continue
            rel,path=entry
            try:
                if rel not in cache:
                    digest=hashlib.sha256()
                    with path.open('rb') as f:
                        if f.read(4)!=b'DDS ':continue
                        for block in iter(lambda:f.read(65536),b''):digest.update(block)
                    cache[rel]=digest.digest()
            except OSError:continue
            resolved+=1
            distinct.setdefault(cache[rel],dict(c,texture=rel))
        if len(distinct)>1:
            result.append(dict(pair,candidates=list(distinct.values())))
        if resolved<len(pair['candidates']):
            issues.append(dict(**pair['target'],error='图标候选缺失或需要核查，保留原始声明'))
    return result


def pool_conflicts(rows):
    for index,row in enumerate(rows):
        if 'sequence' not in row or row.get('unsupported'):continue
        target={k:row[k] for k in ('file','layer','line','equipment','scope')}
        target['pool_index']=index
        for key in ('weight','models_weight','icons_weight'):
            pair=conflict(key,target,[dict(value=v,position=i) for i,(k,v) in enumerate(row['sequence']) if k==key])
            if pair:yield pair


def label_disputes(labels,key,seen=None,depth=0):
    if seen is None:seen=set()
    if depth>=10 or key in seen or len(seen)>=24:return
    seen.add(key)
    if key in getattr(labels,'alternatives',{}):
        yield key
    elif key in labels:
        for ref in re.findall(r'\$([\w.:-]+)\$',labels[key]):
            yield from label_disputes(labels,ref,seen,depth+1)


def catalog_conflicts(items,graph):
    """Use effective source layers only. Separate pools, countries and languages never compete."""
    emitted=set()
    for item in items:
        for route in item['original_routes']:
            for pair in route.get('review',[]):
                key=pair['field'],pair['target']['key']
                if key not in emitted:
                    emitted.add(key)
                    yield pair
        for evidence in item['memberships']:
            token=evidence.get('icon')
            if not token or not token.startswith('GFX_') or ('sprite',token) in emitted:continue
            emitted.add(('sprite',token))
            records=graph.index.get(('spritetype',token),[])
            if len(records)<2:continue
            try:graph.definition('spritetype',token)
            except ValueError as exc:
                if not str(exc).startswith('Ambiguous definition:'):continue
                layer=max(d['layer'] for d in records)
                pair=conflict('texturefile',dict(key=token,layer=layer),
                              [dict(value=scalar(d['node']['value'],'texturefile'),file=d['relative'],line=d['node']['line'])
                               for d in records if d['layer']==layer])
                if pair:yield pair


def review_with(pairs,reviewer):
    """An optional in-process advisor can only propose a supplied candidate by index."""
    from copy import deepcopy
    results=[]
    for pair in pairs:
        checked=conflict(pair['field'],pair['target'],pair['candidates'])
        if not checked:continue
        choice=reviewer(deepcopy(checked))
        if choice is None:continue
        if type(choice) is not int or not 0<=choice<len(checked['candidates']):
            raise ValueError('建议必须引用现有候选编号')
        results.append(dict(conflict=checked,suggested=choice))
    return results
