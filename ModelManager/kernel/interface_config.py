"""Stage-specific display settings. Tech ownership remains with the host."""
from hio4_tier_plan import project_plan, catalog, host
import hashlib, re

def card_id(uid):
    return 'm'+hashlib.sha256(uid.encode()).hexdigest()[:16]

def role_data(state,*,include_projects=False):
    key=host(state['project'])
    routes={r['archetype']:r.get('name') or r['archetype'] for r in state['routes'] if r.get('archetype')}
    tiers={}
    for role,row in catalog(key).items():
        for t in row.get('tiers',[]):
            eq=t.get('equipment')
            if not eq or not t.get('technology'):continue
            tiers[eq]=dict(role=role,name=routes.get(role,role),equipment=eq,technology=t['technology'],year=t['year'],base=t.get('base') or eq,parent=t.get('parent',''),sprite=row.get('sprite',''),family=row.get('family') or role,level=t.get('level',''),tech_file=t.get('tech_file',''),equipment_file=t.get('equipment_file',''))
    if include_projects:
        from special_positions import project_outputs
        for eq,item in project_outputs(state['project']).items():
            if eq in tiers:
                tiers[eq]['special']=item['special']
            else:
                tiers[eq]=dict(item,name=routes.get(item['role'],item['role']))
        for row in catalog(key).values():
            for t in row.get('tiers',[]):
                if t.get('project_tech') and t['equipment'] in tiers:
                    tiers[t['equipment']].setdefault('special',[]).append(dict(
                        project=t['technology'],equipment=t['equipment'],file=t['tech_file'],viaTech=True))
    # A single technology can unlock several airframes with different equipment suffixes.
    # Prefer the tech's own number. Keep the numbered base for legacy unnumbered IDs.
    tech_numbers={}
    ordinal={}
    for entry in sorted(tiers.values(),key=lambda t:(t['base']!=t['equipment'],t['year'],t['equipment'])):
        if entry.get('projectOnly'):continue
        tech=entry['technology']
        siblings=ordinal.setdefault(entry['role'],{})
        position=siblings.setdefault(tech,len(siblings)+1)
        suffix=re.search(r'_(\d{1,2})$',tech) or re.search(r'_(\d{1,2})$',entry['base'])
        entry['number']=tech_numbers.setdefault(tech,int(suffix[1]) if suffix else position)
    for entry in tiers.values():
        if entry.get('projectOnly'):
            entry['number']=tech_numbers.setdefault(entry['technology'],1)
    from native_fields import definitions
    native=definitions(state['project'],tiers)
    if include_projects:
        from special_positions import project_sources
        native['projects']=project_sources(state['project'],tiers)
    from interface_names import dictionary
    native['translations']=dictionary(state['project'],tiers,native)
    from titles_027f3 import research_names
    research_names(tiers,native['translations'],state['project'])
    return key,tiers,native

def ui_catalog(state):
    key,tiers,native=role_data(state,include_projects=True)
    from special_export import include_grants
    from cross_export import parse_header, words
    from cross_language import roots
    from collections import defaultdict
    # Match the exporter's explicit equipment overrides and named country groups.
    # Dynamic scopes and inherited rows are resolved in the final export review.
    links=[]
    seen=set()
    def add(uid,tag,eq):
        if eq in tiers and tag!='GEN' and (tag,eq,uid) not in seen:
            links.append([tag,eq,uid])
            seen.add((tag,eq,uid))
    bindings={(d['model_uid'],d['game_tag']):d for d in state['deployments']
              if not d.get('deleted') and d.get('enabled',True)}
    models={m['model_uid']:m for m in state['models'] if m.get('enabled') and not m.get('deleted')
            and not m.get('host_unmapped')}
    plan=include_grants(state,project_plan(state))
    assigned=defaultdict(list)
    # A navigation hint is never an assignment. Keep it out of links, card IDs
    # and the export plan, even when there is only one tier for the role.
    preview=[]
    by_role=defaultdict(list)
    for t in tiers.values():
        if not t.get('projectOnly'):by_role[t['role']].append(t)
    from hio4_tier_plan import entries as tier_entries
    for (uid,tag,role),tier in tier_entries(plan):
        if tier.get('equipment'):
            assigned[uid,tag].append(tier['equipment'])
        elif tier.get('mode') in ('early','ambiguous') and uid in models and tag!='GEN' and (uid,tag) in bindings:
            rule=bindings[uid,tag].get('cross') or {}
            if not rule.get('enabled',True) or words(rule.get('equipment','')):continue
            options=[t for t in by_role[role] if tier.get('year') in (None,t['year'])]
            if options:
                first=min(options,key=lambda t:(t['year'],t['equipment']))
                preview.append([tag,first['equipment'],uid])
    for (uid,tag),binding in bindings.items():
        rule=binding.get('cross') or {}
        if uid in models and rule.get('enabled',True):
            for eq in words(rule.get('equipment','')) or assigned[uid,tag]:add(uid,tag,eq)
    groups=None
    countries={c['country_uid']:c['source_tag'] for c in state['countries']}
    origins={f['family_uid']:countries.get(f['country_uid']) for f in state['families']}
    for uid,model in models.items():
        for rule in model.get('cross_rules',[]):
            if not rule.get('enabled',True) or rule.get('scope')!='countries':continue
            if groups is None:groups=parse_header(state['project'])
            target={f:words(rule.get(f,'')) for f in ('countries','groups','exclude')}
            for tag in roots(target,groups):
                for eq in words(rule.get('equipment','')) or assigned[uid,origins.get(model['family_uid'])]:
                    add(uid,tag,eq)
    for t in tiers.values():
        candidates=native['units'].get(t['role'],[])
        if not candidates:continue
        name=t['role'].removesuffix('_equipment')
        chosen=next((u for u in candidates if u['name']==name),None)
        if not chosen and key=='vanilla' and t['role']=='ship_hull_heavy':
            # Preview one ship type explicitly. Armor modules determine the actual design.
            chosen=next((u for u in candidates if u['name']=='battleship'),None)
        if not chosen and key=='vanilla' and t['role'].endswith('_tank_chassis'):
            armor=t['role'].removesuffix('_tank_chassis')+'_armor'
            chosen=next((u for u in candidates if u['name']==armor),None)
        if not chosen:chosen=next((u for u in candidates if u['sprite']==t['sprite']),None)
        if not chosen and len(candidates)==1:chosen=candidates[0]
        if chosen:
            t['sprite']=chosen['sprite']
            t['unit']=chosen['name']
    from native_fields import host_country_tags
    from owned_assets import namespace
    work=namespace(state['project']) if state['project'].get('file_prefix') else ''
    return dict(titleWork=work,host=key,hostTags=host_country_tags(state['project']),tiers=list(tiers.values()),links=links,
                preview=[p for p in preview if tuple(p) not in seen],cardIds={uid:card_id(uid) for _,_,uid in links},native=native)

def export_config(project,country,equipment,role,technology,cfg,research_defaults=None,production_defaults=None):
    # Keep inherited resources live until export. Never mutate a project during compilation.
    production=dict(cfg.get('生产') or {})
    tech=dict(cfg.get('科技') or {})
    scope=host(project)+'/*/@tech/'+technology
    shared=project.get('interface_configs',{}).get(scope,{}).get('科技',{})
    name1=shared.get('名称') or tech.get('名称') or {}
    from titles_027f3 import title_value,follows_research
    tech['名称']=title_value(name1,research_defaults)
    name3=production.get('名称')
    production['名称']=(dict(tech['名称']) if follows_research(project,'Name3',name3)
                       else title_value(name3,production_defaults))
    typ=project.get('interface_configs',{}).get(f'{host(project)}/*/@type/{equipment}',{})
    if typ.get('生产',{}).get('副标题'):
        production['副标题']=typ['生产']['副标题']
    configs=project.get('interface_configs',{})
    explicit_full=any(configs.get(f'{host(project)}/{scope}/@full',{}).get(equipment)
                      for scope in ('*',country))
    if not explicit_full and follows_research(project,'Name4',production.get('副标题')):
        production['副标题']=dict(tech['名称'])
    from utt_stages import native_production_title
    production['空底盘']=native_production_title(role,equipment)
    if not production.get('模型') or production['模型']=='跟随科研':
        production['模型']=tech.get('模型') or '原版'
    if not production.get('图标') or production['图标']=='跟随科研':
        source=tech.get('图标','原版')
        if source=='原版':
            from host_art import image
            match=image(project,country,technology) or image(project,country,equipment)
            if match:source=match['key']
        production['图标']=source
        if source=='图库':production['图片']=tech.get('图片')
    designer={'选模换名':True,**cfg.get('设计器',{}),'名称':{'mode':'自动'}}
    return {**cfg,'科技':tech,'生产':production,'设计器':designer}

def stage_lines(cfg,group,quote,icons):
    def ref(uid):
        if uid in ('原版','最高权重'):return uid
        if uid not in group:raise ValueError('界面配置引用已移出本档位的型号，请重新选择或重置')
        return card_id(uid)
    def name(d):
        mode=d['mode']
        if mode in ('自动','原版'):return mode
        if mode=='key':
            if not re.fullmatch('[A-Za-z0-9_]+',d.get('key','')):raise ValueError('本地化键需使用字母、数字和下划线')
            return '{ 键 = '+d['key']+' }'
        zh=d.get('zh','').strip()
        en=d.get('en','').strip()
        if not (zh or en):raise ValueError('请至少填写一个语言的名称')
        return '{ 简中 = '+quote(zh or en)+' 英文 = '+quote(en or zh)+' }'
    lines=[]
    for stage in ('科技','生产','设计器'):
        fields=cfg.get(stage,{})
        parts=[]
        if stage=='设计器':
            for flag,initial in [('选模换图',True),('选模换名',True),('保护输入',False),('覆盖原版型号名',False)]:
                if flag=='覆盖原版型号名' and flag not in fields:continue
                parts.append(flag+' = '+('是' if fields.get(flag,initial) else '否'))
        if stage=='生产' and fields.get('空底盘'):parts.append('类型 = 空底盘')
        for k in {'科技':('名称','描述'),'生产':('名称','副标题'),'设计器':('名称',)}[stage]:
            if fields.get(k):parts.append(k+' = '+name(fields[k]))
        for k in ('图标','模型','装备匹配') if stage=='设计器' else ('图标','模型'):
            if fields.get(k):
                if k=='图标' and fields[k]=='图库':
                    icon=next((i for i in icons if i.get('icon_uid')==fields.get('图片') and not i.get('deleted') and i.get('enabled',True)),None)
                    if not icon:raise ValueError(stage+' 指定的图标不在项目中')
                    path=icon['relative_path'].replace(chr(92),'/')
                    if not re.fullmatch(r'GFX_\w+|gfx/[\w./-]+\.dds',path) or '..' in path:raise ValueError(stage+' 图标需要有效的 GFX 键或 DDS 路径')
                    parts.append('图标 = '+quote(path))
                    continue
                if stage=='生产' and k=='图标' and re.fullmatch(r'GFX_\w+',fields[k]):
                    parts.append('图标 = '+quote(fields[k]))
                    continue
                choice=ref(fields[k])
                if stage=='设计器' and k!='装备匹配':
                    choice='{ '+('选中' if fields.get(k+'选中') else '预览')+' = '+choice+' }'
                parts.append(k+' = '+choice)
        if parts:lines.append('    '+stage+' = { '+' '.join(parts)+' }')
    return lines

def config(state,country,equipment):
    return state['project'].get('interface_configs',{}).get(host(state['project'])+'/'+country+'/'+equipment,{})

