"""Project title defaults and the F3 localisation-key protocol."""
from collections import defaultdict
import json
import re
from hio4_symbols import TOKEN

DEFAULT_FORMAT='{role} [{year}]'
FIELDS=('Name1','Name3','Name4')


def formats(project):
    follow=project.get('interface_name_follow',{})
    if (not isinstance(follow,dict) or set(follow)-{'Name3','Name4'}
            or any(type(value)!=bool and value!="format" for value in follow.values())):
        raise ValueError('只有 Name3 和 Name4 可以设置是否跟随 Name1')
    raw=project.get('interface_name_formats',{})
    if not isinstance(raw,dict) or set(raw)-set(FIELDS):
        raise ValueError('界面名称格式需要 Name1、Name3 或 Name4')
    result={}
    for field in FIELDS:
        value=raw.get(field,DEFAULT_FORMAT)
        if (not isinstance(value,str) or not value.strip() or len(value)>160 or
            re.search(r'["$\\\x00-\x1f]',value) or re.search(r'[{}]',TOKEN.sub('',value)) or
            any(m[1] not in ('role','year') for m in TOKEN.finditer(value))):
            raise ValueError(field+' 名称格式无效，请使用 {role}、{year} 和单行纯文本')
        result[field]=value.strip()
    for field,mode in follow.items():
        if mode=='format':result[field]=result['Name1']
    return result


def follows_research(project,field,setting=None):
    mode=(setting or {}).get('mode')
    if field=='Name3' and mode=='跟随科研':return True
    return mode in (None,'定位年份','自动') and project.get('interface_name_follow',{}).get(field,False) is True


def caption(pattern,role,year):
    values={'role':role,'year':str(year)}
    return TOKEN.sub(lambda m:values[m[1]],pattern).strip()


def role_label(t,lang,table):
    # Use the localised role, never a country's model name or the research title.
    for key in t.get('names',{}).get('roles',[]):
        seen=set()
        while key and key not in seen and len(seen)<12:
            seen.add(key)
            text=table.get(key,{}).get('text','').strip()
            if re.fullmatch(r'\$[\w.-]+\$',text):
                key=text[1:-1]
                continue
            if text and not re.search(r'["$\\\x00-\x1f]',text):
                return text
            break
    fallback=t['role'].removesuffix('_equipment').replace('_',' ').title()
    value=t.get('name') if lang=='zh' else fallback
    return value if value and not re.search(r'["$\\\x00-\x1f]',value) else fallback


def research_names(tiers,translations,project=None):
    patterns=formats(project or {})
    by_tech=defaultdict(list)
    for t in tiers.values():
        t['defaults']={}
        t['production_defaults']={}
        t['research_defaults']={}
        if not t.get('technology') or not t.get('year') or t.get('projectOnly'):continue
        by_tech[t['technology']].append(t)
        for lang,table in translations.items():
            role=role_label(t,lang,table)
            t['defaults'][lang]=caption(patterns['Name4'],role,t['year'])
            t['production_defaults'][lang]=caption(patterns['Name3'],role,t['year'])
            t['research_defaults'][lang]=caption(patterns['Name1'],role,t['year'])
    for group in by_tech.values():
        base=min(group,key=lambda r:(r['base']!=r['equipment'],r['role'].startswith('cv_'),
                                     len(r['role']),r['equipment']))
        for t in group:
            t['research_defaults']=base['research_defaults']
            if follows_research(project or {},'Name3'):t['production_defaults']=t['research_defaults']
            if follows_research(project or {},'Name4'):t['defaults']=t['research_defaults']


def title_value(setting,default):
    mode=(setting or {}).get('mode')
    if mode in (None,'定位年份','自动'):
        return dict(mode='text',**default) if default else dict(mode='原版')
    return setting


def production_key(work,tag,eq):
    return checked('H4_N3_'+work[3:]+'_'+('ALL' if tag=='*' else tag)+'_'+eq)


def native_value(key,setting):
    mode=setting['mode']
    if mode=='text':return bilingual(setting)
    if mode=='key':
        ref=checked(setting.get('key'))
        if ref!=key:return dict.fromkeys(('zh','en'),'$'+ref+'$')
    return {}


def checked(key):
    if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_]{1,180}',key):
        raise ValueError('无效名称键 '+str(key))
    return key


def bilingual(setting):
    zh,en=(str(setting.get(lang) or '').strip() for lang in ('zh','en'))
    if not (zh or en) or re.search(r'["$\\\x00-\x1f]',zh+en):
        raise ValueError('名称必须为非空单行纯文本，不能含引号、反斜杠或美元符号')
    return dict(zh=zh or en,en=en or zh)


def compile_titles(state,files,work,*,catalogue=None):
    from interface_config import role_data
    host,tiers,_=catalogue or role_data(state)
    project=state['project']
    configs=project.get('interface_configs',{})
    titles={}
    loc={'zh':{},'en':{}}
    defaults={}
    manual={}
    linked_types={}
    def native(field,key,default,setting):
        key=checked(key)
        value=native_value(key,title_value(setting,default))
        selected=manual if (setting or {}).get('mode') in ('text','key','原版') else defaults
        target=(field,key)
        if selected.setdefault(target,value)!=value:
            raise ValueError('同一原生键有多个名称，请统一设置 '+field+' '+key)

    for owner in files['hio4/owners.tsv'].splitlines()[1:]:
        tag,profile=owner.split()
        for line in files.get('hio4/stages_'+profile+'.tsv','').splitlines():
            eq=line.split('\t')[0]
            t=tiers.get(eq)
            if not t or not t.get('technology') or t.get('projectOnly'):continue
            cfg=configs.get(f'{host}/{tag}/{eq}',{})
            prod=cfg.get('生产',{})
            name4=configs.get(f'{host}/*/@type/{eq}',{}).get('生产',{}).get('副标题') or prod.get('副标题')
            labels=t.get('defaults',{})
            full=configs.get(f'{host}/*/@full',{}).get(eq,{})
            if full and not name4:name4=dict(mode='text',**{**labels,**full})
            linked=follows_research(project,'Name4',name4)
            if linked:
                if eq!=t['technology']:linked_types[checked(eq)]=checked(t['technology'])
            else:native('Name4',eq,labels,name4)
            # A derived-only stage must not introduce a new research override.
            if t['base']!=eq:continue
            tech=checked(t['technology'])
            shared=configs.get(f'{host}/*/@tech/{tech}',{})
            name1=shared.get('科技',{}).get('名称') or cfg.get('科技',{}).get('名称')
            native('Name1',tech,t.get('research_defaults',{}),name1)
            name3=prod.get('名称')
            name3=({'mode':'跟随科研'} if follows_research(project,'Name3',name3)
                   else title_value(name3,t.get('production_defaults')))
            mode=name3['mode']
            if mode=='text':
                from owned_assets import namespace
                source='h4_'+namespace(project) if project.get('file_prefix') else work
                key=production_key(source,tag,eq)
                for lang,text in bilingual(name3).items():loc[lang][key]=text
            elif mode=='key':key=checked(name3.get('key'))
            elif mode=='跟随科研':key=tech
            else:key=''
            titles[tag+'/'+eq]=key
    # Keep the equipment key. A research title can itself point back to a
    # native equipment key, so avoid emitting circular localisation aliases.
    for eq,tech in linked_types.items():
        if ('Name4',eq) in manual:continue
        source=manual.get(('Name1',tech),defaults.get(('Name1',tech),{}))
        if source.get('zh')=='$'+eq+'$':continue
        defaults['Name4',eq]=source or dict.fromkeys(('zh','en'),'$'+tech+'$')
    # Some hosts give the unlock and its equipment exactly the same native key.
    resolved={}
    for (_,key),value in {**defaults,**manual}.items():
        if resolved.setdefault(key,value)!=value:
            raise ValueError('Name1 和 Name4 共用宿主键 '+key+'，请设置相同的值')
        for lang,text in value.items():loc[lang][key]=text
    for lang,folder in [('zh','simp_chinese'),('en','english')]:
        if not loc[lang]:continue
        rows=['l_'+folder+':']
        for key,text in sorted(loc[lang].items()):
            rows.append(' '+key+':0 '+json.dumps(text,ensure_ascii=False))
        files[f'localisation/replace/{work}_names_l_{folder}.yml']='\ufeff'+'\n'.join(rows)
    return titles
