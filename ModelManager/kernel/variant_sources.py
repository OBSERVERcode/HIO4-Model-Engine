"""Static equipment design evidence, including designs with no explicit entity."""
from collections import Counter, defaultdict
import re

from hio4_source_relinks import VARIANT_EFFECTS
from hio4_source_scan import parse, TOKEN, scalar, fields
from source_layers import project_files

ENTRY=re.compile(r'\b(?:create|set)_equipment_variant\s*=',re.I)
HISTORY=re.compile(r'^history/(?:countries|units)/([A-Z0-9]{3})(?=[ _.-])')
BRANCHES={'if','else_if','else'}
META=('name_group','parent_version','obsolete','design_team','show_position','mark_older_equipment_obsolete')
DYNAMIC={'owner','controller','overlord','capital_scope','prev','root','from','this','faction_leader'}
PREDICATES={'original_tag','tag','is_in_faction_with','has_government','has_dlc','has_tech',
            'has_country_flag','is_in_faction','is_subject_of','has_cosmetic_tag'}


def tests(nodes,parents=()):
    """Searchable predicates. Preserve raw clauses too, including negation and scope."""
    for node in nodes:
        k=node['key'] or ''
        if isinstance(node['value'],list):
            yield from tests(node['value'],parents+(k,))
        elif k.lower() in PREDICATES or k.lower().startswith('has_dlc_'):
            yield dict(key=k,op=node['op'],value=node['value'],line=node['line'],path=list(parents))


def read_script(text,rel,issues):
    """For truncated history only, recover complete children and mark the entire file read-only."""
    try:
        return parse(text),False
    except ValueError as exc:
        if str(exc)!='unclosed block' or not rel.startswith('history/'):raise
        stack=[]
        for m in TOKEN.finditer(text):
            if m[0]=='{':stack.append(m.start())
            elif m[0]=='}':stack.pop()
        if not stack or len(stack)>32:raise
        nodes=parse(text+'\n'+'}'*len(stack),spans=True)
        issues.append(dict(file=rel,error='unclosed block',recovered=True,
                           open_lines=[text.count('\n',0,i)+1 for i in stack]))
        # A synthesized closing token must never complete a design or an override.
        def prune(items):
            for node in items:
                if node['end']>len(text):
                    if (node['key'] or '').lower() in VARIANT_EFFECTS:
                        node['value']=None
                    else:prune(node['value'])
        prune(nodes)
        return nodes,True


def frame(node,previous):
    key=node['key'] or ''
    low=key.lower()
    data=node['value']
    out=dict(key=key,line=node['line'])
    if low in ('focus','focus_tree','shared_focus','country_event','news_event','state_event'):
        out['id']=scalar(data,'id')
    if low=='option':out['name']=scalar(data,'name')
    for item in data:
        if (item['key'] or '').lower() in ('limit','trigger'):
            predicates=list(tests(item['value'])) if isinstance(item['value'],list) else []
            out.setdefault('guards',[]).append(dict(key=item['key'],line=item['line'],code=item['code'],tests=predicates))
        if item['key'] in ('visible','available','allow','limit') and isinstance(item['value'],list):
            for test in item['value']:
                if test['key']=='is_special_project_completed' and test['op']=='=' and isinstance(test['value'],str):
                    out.setdefault('projects',[]).append(dict(project=test['value'].removeprefix('sp:'),
                        condition=item['key'],line=test['line']))
    if low in ('else_if','else'):out['preceding_branches']=list(previous)
    return out


def contexts(nodes,targets,trail=()):
    """Build frames only for ancestors that contain a requested declaration or call."""
    previous=[]
    for node in nodes:
        key=(node['key'] or '').lower()
        if key not in ('else_if','else'):previous=[]
        if key in targets:
            yield node,[frame(parent,prior) for parent,prior in trail]
        elif isinstance(node['value'],list):
            yield from contexts(node['value'],targets,trail+((node,tuple(previous)),))
        if key in BRANCHES:previous.append(node['line'])


def context(rel,trail):
    history=HISTORY.match(rel)
    tag=history[1] if history else None
    info=dict(path=trail)
    if rel.startswith('common/scripted_effects/') and trail:
        info['effect']=trail[0]['key']
    for part in trail:
        key=part['key']
        low=key.lower()
        if re.fullmatch(r'\d{4}\.\d{1,2}\.\d{1,2}',key):info['date']=key
        if low in ('focus','shared_focus'):info['focus']=part.get('id')
        if low.endswith('_event') and part.get('id'):info['event']=part['id']
        if low in ('effect_tooltip','custom_effect_tooltip'):info['tooltip']=True
        if low in DYNAMIC or low.startswith(('every_','random_','any_','event_target:','var:')):
            tag=None
            info['dynamic']=True
        elif re.fullmatch('[A-Z][A-Z0-9]{2}',key) and key not in ('NOT','AND','XOR'):
            tag=key
    info['conditional']=bool(info.get('dynamic') or info.get('tooltip') or info.get('date')
        or not rel.startswith('history/') or any(p.get('guards') or p['key'].lower() in BRANCHES for p in trail))
    return tag,info


def assets(body):
    return [dict(key=f['key'].lower(),value=f['value'],line=f['line']) for f in body
            if (f['key'] or '').lower() in ('icon','model') and isinstance(f['value'],str)]


def designs(nodes,rel,recovered=False):
    for node,trail in contexts(nodes,set(VARIANT_EFFECTS)):
        body=node['value']
        if not isinstance(body,list):continue
        tag,ctx=context(rel,trail)
        options=[]
        for group,items in enumerate(fields(body,'optional_assets'),1):
            if not isinstance(items,list):continue
            for index,option in enumerate(items,1):
                data=option['value']
                options.append(dict(group=group,option=index,line=option['line'],key=option['key'],
                    resources=assets(data) if isinstance(data,list) else [],
                    extra=[n['code'] for n in data if (n['key'] or '').lower() not in ('icon','model')]
                          if isinstance(data,list) else [option['code']]))
        modules=sorted({n['value'] for b in fields(body,'modules') if isinstance(b,list) for n in b
                        if n['key'] and isinstance(n['value'],str) and n['value']!='empty'})
        yield dict(kind=node['key'].lower(),line=node['line'],equipment=scalar(body,'type'),modules=modules,
                   country=tag,context=ctx,source_name=scalar(body,'name'),recovered=recovered,
                   resources=assets(body),options=options,**{k:scalar(body,k) for k in META})


def model_links(row):
    for group in [row,*row['options']]:
        models=[e for e in group['resources'] if e['key']=='model']
        icons=[e for e in group['resources'] if e['key']=='icon']
        for model in models:
            direct=group is row
            evidence={k:row[k] for k in ('country','equipment','source_name','context','recovered',*META)}
            evidence.update(kind=row['kind']+('.model' if direct else '.optional_assets'),
                            line=row['line'] if direct else model['line'],variant_line=row['line'],
                            icon=icons[0]['value'] if len(models)==len(icons)==1 else None)
            if row.get('modules'):evidence['modules']=row['modules']
            if not direct:evidence.update(option=group['option'],option_group=group['group'])
            yield model,evidence


def query(q):
    """Inspect active declarations and direct scripted-effect calls, never execute scripts."""
    for key in ('dependency_roots','equipment','countries'):
        if not isinstance(q.get(key,[]),list) or not all(isinstance(x,str) and x for x in q.get(key,[])):
            raise ValueError(key+' 需要字符串列表')
    roots=[*q.get('dependency_roots',[]),q['source_path']]
    issues,shadowed,rows=[],[],[]
    files=project_files(roots,('common','history','events'),'.txt',shadowed=shadowed)
    effects=set()
    calls=defaultdict(list)
    deferred=[]
    def collect_calls(nodes,site):
        for node,trail in contexts(nodes,effects):
            tag,ctx=context(site['file'],trail)
            calls[node['key'].lower()].append(dict(site,line=node['line'],country=tag,context=ctx))
    # Learn which effect names matter before reading their callers.
    pattern=None
    for layer,rel,path in sorted(files,key=lambda f:not f[1].startswith('common/scripted_effects/')):
        site=dict(layer=layer,file=rel)
        definition=rel.startswith('common/scripted_effects/')
        try:
            text=path.read_text('utf-8-sig')
            if not definition and pattern is None and effects:
                pattern=re.compile(r'\b(?:'+'|'.join(map(re.escape,sorted(effects)))+r')\s*=',re.I)
            declarations=ENTRY.search(text)
            if not declarations and not (pattern and pattern.search(text)):
                if definition:deferred.append((path,site,None))
                continue
            nodes,recovered=read_script(text,rel,issues)
            if declarations and (not q.get('source_only') or layer==len(roots)-1):
                for row in designs(nodes,rel,recovered):
                    if q.get('equipment') and row['equipment'] not in q['equipment']:continue
                    if q.get('countries') and row['country'] not in q['countries']:continue
                    rows.append(dict(site,**row))
                    if effect:=row['context'].get('effect'):effects.add(effect.lower())
            if definition:deferred.append((path,site,nodes))
            elif effects:collect_calls(nodes,site)
        except (ValueError,OSError,RecursionError) as exc:
            issues.append(dict(site,error=str(exc)))
    if effects:
        for path,site,nodes in deferred:
            try:
                if nodes is None:
                    text=path.read_text('utf-8-sig')
                    folded=text.lower()
                    if not any(name in folded for name in effects):continue
                    nodes=parse(text)
                # Ignore top-level definitions themselves.
                for node in nodes:
                    if isinstance(node['value'],list):
                        collect_calls(node['value'],dict(site,caller=node['key']))
            except (ValueError,OSError,RecursionError) as exc:
                issues.append(dict(site,error=str(exc)))
    categories=Counter('direct' if any(r['key']=='model' for r in row['resources']) else
                       'optional' if row['options'] else 'icons' if row['resources'] else 'plain' for row in rows)
    result=dict(summary=dict(total=len(rows),kinds=dict(categories),recovered=sum(r['recovered'] for r in rows),
                effects=len(effects),calls=sum(map(len,calls.values())),issues=len(issues)),
                issues=issues,shadowed=shadowed,calls=dict(calls))
    from local_review import variant_conflicts,check_icons
    result['ai_review']=check_icons(list(variant_conflicts(rows)),roots,issues)
    result['summary']['issues']=len(issues)
    if q.get('include_rows'):result['rows']=rows
    return result
