"""Per-application evidence and opt-in conversion to the manager's existing B rules."""
from collections import defaultdict
import json
import re
from hio4_source_scan import scalar
from source_layers import project_files
from local_review import conflict, label_disputes

SCOPES={'default','europe','asia','north_america','south_america','middle_east','africa','australia'}
FILTERS=('sub_units','cultures','ideologies')
WEIGHTS=('weight','models_weight','icons_weight')
LISTS=(*FILTERS,'models','icons')


def pool_record(pool):
    data=pool['value']
    info={'line':pool['line']}
    problems=[]
    for node in data:
        key,value=node['key'],node['value']
        if key in info and key in (*WEIGHTS,'models','icons'):
            extra=pool_record(dict(value=[node],line=node['line']))
            if key not in extra:problems.append(str(key))
            else:info.setdefault('sequence',[(k,info[k]) for k in info if k!='line']).append((key,extra[key]))
            continue
        if key in info or node['op']!='=':
            problems.append(str(key))
            continue
        elif key in LISTS and isinstance(value,list) and all(
                a['key'] is None and isinstance(a['value'],str) for a in value):
            info[key]=[a['value'] for a in value]
        elif key in WEIGHTS and isinstance(value,str) and re.fullmatch(r'-?\d+(?:\.\d+)?',value):
            info[key]=value
        elif key=='limit' and isinstance(value,list):
            info[key]='\n'.join(a['code'] for a in value)
        else:
            problems.append(str(key))
            continue
        if 'sequence' in info and key in (*LISTS,*WEIGHTS,'limit'):
            info['sequence'].append((key,info[key]))
    if problems:info['unsupported']=problems
    info['paired']=not problems and 'sequence' not in info and len(info.get('models',[]))==len(info.get('icons',[]))==1
    return info


def pool_evidence(nodes):
    result={}
    for pool in nodes:
        if pool['key']!='pool' or not isinstance(pool['value'],list):
            continue
        info=pool_record(pool)
        for node in pool['value']:
            if node['key']=='models':result[id(node)]=info
    return result


class Labels(dict):
    def __init__(self):
        super().__init__()
        self.sites={}
        self.conflicts=set()
        self.alternatives={}


def localisation(roots,issues=None):
    """Use the mounted files, not model prefixes. Don't flatten same-level disagreements."""
    languages={lang:Labels() for lang in ('english','simp_chinese')}
    roots=[root.parent if root.name.lower()=='gfx' else root for root in roots]
    files=project_files(roots,('localisation',),'.yml',issues=issues)
    for replace,layer,rel,path in sorted(('replace' in rel.lower().split('/'),layer,rel,path)
                                         for layer,rel,path in files):
        lang=None
        with path.open(encoding='utf-8-sig',errors='replace') as f:
            for no,line in enumerate(f,1):
                head=re.match(r'^\s*l_(\w+):\s*(?:#.*)?$',line)
                if head:
                    lang=head[1]
                    if lang not in languages:break
                    continue
                if lang is None:
                    lang=next((k for k in languages if k in path.parts or path.stem.endswith('_l_'+k)),None)
                if lang not in languages:continue
                m=re.match(r'\s*([^:#\s]+):\d*\s*(".*?")\s*(?:#.*)?$',line)
                if not m:continue
                try:value=json.loads(m[2])
                except ValueError:continue
                labels=languages[lang]
                key=m[1]
                prev=labels.sites.get(key)
                if prev and (replace,layer)==prev[:2]:
                    if value!=labels.get(key):
                        if key not in labels.alternatives:
                            labels.alternatives[key]=[dict(value=labels[key],layer=layer,file=prev[2],line=prev[3])]
                        choices=labels.alternatives[key]
                        if all(c['value']!=value for c in choices):
                            choices.append(dict(value=value,layer=layer,file=rel,line=no))
                        labels.conflicts.add(key)
                        labels.pop(key,None)
                    continue
                labels.conflicts.discard(key)
                labels.alternatives.pop(key,None)
                labels[key]=value
                labels.sites[key]=(replace,layer,rel,no)
    return languages


def translated(labels,key):
    chain=[]
    def expand(token,seen):
        if token in seen or len(seen)>=10 or token not in labels or len(chain)>=24:
            raise ValueError
        site=getattr(labels,'sites',{}).get(token)
        if site:chain.append(dict(key=token,layer=site[1],file=site[2],line=site[3]))
        return re.sub(r'\$([\w.:-]+)\$',lambda m:expand(m[1],seen|{token}),labels[token])
    try:value=expand(key,set())
    except ValueError:return None
    if not value or any(s in value for s in ('$','[',']','\n')):return None
    return dict(key=key,value=value,chain=chain)


def resource_chain(graph,entity):
    result=[]
    seen=set()
    while entity and entity not in seen:
        seen.add(entity)
        try:d=graph.definition('entity',entity)
        except ValueError:break
        data=d['node']['value']
        result.append(dict(entity=entity,file=d['relative'],line=d['node']['line'],layer=d['layer'],
                           mesh=scalar(data,'pdxmesh'),clone=scalar(data,'clone')))
        entity=scalar(data,'clone')
    return result


def describe(item,names,lookup,graph):
    """Never let one country's variant, label or icon supply another country's model."""
    links=item['memberships']
    item['entity_chain']=resource_chain(graph,item['entity'])
    contexts=defaultdict(list)
    for i,e in enumerate(links):
        if e.get('kind') in ('equipment','technology.enable_equipments','set_technology'):
            contexts[e.get('equipment'),e.get('country')].append(i)
    routes=[]
    for i,e in enumerate(links):
        eq=e.get('equipment')
        kind=e.get('kind','graphic_db.models')
        if not eq or kind in ('equipment','set_technology','technology.enable_equipments'):continue
        country=e.get('country')
        specific=bool(re.fullmatch('[A-Z][A-Z0-9]{2}',country or ''))
        context=contexts[eq,country]
        pool=e.get('pool',{})
        direct=kind.endswith(('.model','.optional_assets')) and kind.startswith(('create_','set_'))
        route=dict(index=i,context=context,kind=kind,scope=country,equipment=eq)
        if direct:
            route['preset']=dict(name=e.get('source_name'),conditions=e.get('context',{}),
                                 recovered=e.get('recovered',False))
        route['evidence']=('可选预设' if kind.endswith('.optional_assets') else '直接预设' if direct else
                           '同池单组' if pool.get('paired') else '同权候选' if e.get('weight_hint') else
                           '原生池' if pool else '静态线索')
        tags=[country+'_',''] if specific else ['']
        keys=[]
        if direct and e.get('source_name'):keys.append(e['source_name'])
        keys.extend([item['entity'],item['entity'].removesuffix('_entity')])
        specific_keys=set(keys)
        for k in ('variant_name','derived_variant_name'):
            stems={links[n][k] for n in context if links[n].get(k)}
            if len(stems)==1:keys.extend(p+next(iter(stems)) for p in tags)
        for p in tags:keys.extend([p+eq,p+eq+'_short'])
        for lang,field in [('english','en'),('simp_chinese','zh')]:
            labels=names.get(lang,{})
            for k in dict.fromkeys(keys):
                disputed=list(dict.fromkeys(label_disputes(labels,k)))
                if disputed:
                    route.setdefault('conflicts',[]).append(k)
                    for ref in disputed:
                        pair=conflict(lang,dict(key=ref),labels.alternatives[ref])
                        if pair:route.setdefault('review',[]).append(pair)
                    break
                if k in labels:
                    val=translated(labels,k)
                    if val:route[field]=dict(val,level='型号' if k in specific_keys else '装备')
                    else:route.setdefault('conflicts',[]).append(k)
                    break
                if field=='en' and direct and k==e.get('source_name') and ' ' in k:
                    route[field]=dict(value=k,chain=[],key=k,level='预设')
                    break
        token=pool['icons'][0] if pool.get('paired') else e.get('icon')
        if token:
            route['icon']=token
            if found:=lookup(token):
                route['dds']=found['icon_path']
                route['icon_layer']=found['icon_layer']
                if token.startswith('GFX_'):
                    d=graph.definition('spritetype',token)
                    route['sprite']=dict(file=d['relative'],line=d['node']['line'],layer=d['layer'])
        for p in tags:
            ref='GFX_'+p+eq+'_medium'
            if found:=lookup(ref):
                route['production']=dict(key=ref,path=found['icon_path'])
                break
        # Isolating one member of a multi-model pool would change who shares the icons.
        supported=(specific or country in SCOPES) and country!='GEN' and re.fullmatch(r'\w+',eq,re.ASCII)
        single=pool and not pool.get('unsupported') and 'sequence' not in pool and pool.get('models')==[item['entity']]
        route['native']=bool(supported and single and all(re.fullmatch(r'[A-Za-z0-9_.-]+|gfx/[A-Za-z0-9_./-]+\.dds',x)
            for x in pool.get('icons',[])))
        route['managed']=bool(supported and (pool.get('paired') or kind=='create_equipment_variant.model'
                              and not e.get('recovered') and not e.get('context',{}).get('conditional'))
                              and re.fullmatch(r'gfx/[A-Za-z0-9_./-]+\.dds',route.get('dds',''))
                              and re.fullmatch(r'[A-Za-z0-9_]+',item['entity']) and not route.get('conflicts'))
        routes.append(route)
    item['original_routes']=routes
    for r in routes:
        for pair in r.get('review',[]):
            item['relation'].pop('name_en' if pair['field']=='english' else 'name_zh',None)
            item['relation']['ambiguous']=True
    if routes and all(r['kind'].endswith('.optional_assets') or r.get('preset',{}).get('recovered')
                      or r.get('preset',{}).get('conditions',{}).get('conditional') for r in routes):
        # A branch-specific presentation must not become a global default.
        for key in ('icon_path','name_en','name_zh'):item['relation'].pop(key,None)
        item['relation']['ambiguous']=True
    if len(routes)>1:
        rel=item['relation']
        # Keep alternatives visible but don't pick a global label or icon across divergent branches.
        for field,dest in [('zh','name_zh'),('en','name_en')]:
            values={r.get(field,{}).get('value') for r in routes}
            if len(values)>1:rel.pop(dest,None)
        if len({r.get('dds') for r in routes})>1:
            rel.pop('icon_path',None)
            rel['ambiguous']=True


def import_rules(model):
    """Only build assignments from the immutable scan evidence selected by the user."""
    selected=model.get('original_choices',{})
    if not isinstance(selected,dict):raise ValueError('原始分配格式无效')
    if not selected:return []
    inventory=model['source_inventory']
    if inventory.get('plugin_card'):raise ValueError('已有插件卡不能同时转换原始分配')
    routes={str(r['index']):(r,inventory) for r in inventory.get('original_routes',[])}
    if inventory.get('registration_group',{}).get('decision'):
        for item in inventory.get('aliases',()):
            for r in item.get('original_routes',()):
                routes[f"{item['entity']}:{r['index']}"]=(r,item)
    rules=[]
    modes={}
    for idx in sorted(selected,key=lambda k:routes.get(k,({},None))[0].get('index',-1)):
        r,source=routes.get(idx,(None,None))
        mode=selected[idx]
        if mode not in ('native','managed') or not r or not r[mode]:
            raise ValueError('原始分配已变化或不满足导入条件，请重新确认')
        if modes.setdefault(r['equipment'],mode)!=mode:
            raise ValueError(r['equipment']+' 的原始分配不能混用原生池与插件联动')
        link=source['memberships'][r['index']]
        pool=link.get('pool',{})
        scope=r['scope']
        rule=dict(enabled=True,mode=mode,equipment=r['equipment'],scope=scope if scope in SCOPES else 'countries')
        if scope not in SCOPES:rule['countries']=scope
        for k in FILTERS:
            if k in pool:rule[k]=' '.join(pool[k])
        if 'limit' in pool:rule['limit']=pool['limit']
        if mode=='native':
            if pool.get('icons'):rule['native_icons']=' '.join(pool['icons'])
            else:rule['mode']='models'
        else:
            rule['icon']=r['dds']
            for k in ('zh','en'):
                if r.get(k) and (r[k]['level']!='装备' or r[k]['key'] in (scope+'_'+r['equipment'],scope+'_'+r['equipment']+'_short')):
                    rule['original_'+k]=r[k]['value']
        rule['original_site']=dict(file=link['file'],line=link['line'],kind=r['kind'])
        rules.append(rule)
    return rules
