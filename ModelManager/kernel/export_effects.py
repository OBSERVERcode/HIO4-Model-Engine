"""Draft preview. Use the assignment compiler without delivering assets or changing the project."""
import json
import re
from collections import defaultdict
from hio4_host_profiles import host


def preview(state,q):
    from cross_export import export_cross
    project=state['project']
    key=host(project)
    opt=q['options']
    draft=dict(project,plugin_controls=q['controls'],cross_native=q['native'],
               tier_inheritance={**project.get('tier_inheritance',{}),key:opt['rules']},
               tier_preferences={**project.get('tier_preferences',{}),key:opt['preferences']},
               model_import=dict(project.get('model_import') or {},name_format=opt['format'],format_cards=opt['formatCards']))
    for field in ('interface_name_formats','interface_name_follow'):
        draft[field]=opt['titles'].get(field,{})
    scope=q['delivery']['scope']
    if scope=='stage':raise ValueError('UTT USA · 请使用旧版专用补丁的检查导出')
    return export_cross(dict(state,project=draft),None,all_active=scope=='project',preview_only=True,
                        options=dict(mode=q['delivery']['mode'],name=project['name']),effects=True)


def summarize(state,plan,audit,options,recipients,skipped):
    from interface_config import role_data
    from export_027f import model_first,render_test,numbered,identity
    from titles_027f3 import compile_titles
    from filter_tiers import policy
    project=state['project']
    controls=project.get('plugin_controls',{})
    enhanced=options['mode']=='enhanced'
    multi=enhanced and controls.get('multi027',False)
    advanced=multi or (enhanced and controls.get('b2f',False))
    defaults=multi and controls.get('provide_defaults',True)
    if advanced:model_first(plan,audit,state)
    catalogue=role_data(state)
    _,tiers,native=catalogue
    files={}
    problems=[]
    stages=defaultdict(dict)
    titles={}
    has_cards=bool(plan['跨国']['deployments'])
    if defaults and has_cards:
        work=identity(project)
        # Resolve exactly the same technology textures as the delivered blank cards.
        from export_027f import retained,production_icons_026b2,tech_texture
        roots=retained(project)
        gfx=production_icons_026b2.sprites(roots)
        host_tiers=production_icons_026b2.host_tiers(project)
        def platform_icon(tag,eq):
            return tech_texture(roots[::-1],gfx,host_tiers.get(eq,{}).get('technology'),tag)
        from semantic_assets import card_stems
        from owned_assets import namespace
        files,_,models=numbered(render_test(plan,audit),plan,work,True,platform_icon,
                                stems=card_stems(state,audit),prefix=namespace(project))
        try:
            titles=compile_titles(state,files,work,catalogue=catalogue)
        except ValueError as exc:
            # A shared key collision must not conceal the filter decisions.
            problems.append(str(exc))
        for line in files['hio4/owners.tsv'].splitlines()[1:]:
            tag,profile=line.split()
            order=defaultdict(list)
            for card in files['hio4/'+profile+'.tsv'].splitlines():
                eq,_,_,alias,*_=card.split('\t')
                order[eq].append(models[alias])
            for stage in files.get('hio4/stages_'+profile+'.tsv','').splitlines():
                eq,i,_,_,_,icon=stage.split('\t')
                stages[eq][tag]=dict(entity=order[eq][int(i)],icon=icon)
    languages=('zh','en')
    replacements={}
    for lang,folder in zip(languages,('simp_chinese','english')):
        yml=files.get(f"localisation/replace/{identity(project)}_names_l_{folder}.yml",'')
        replacements[lang]={k:json.loads(text) for k,text in re.findall(r'^ ([\w.-]+):0 (".*")$',yml,re.M)}

    def lookup(key,original=False):
        def resolve(lang,k,seen):
            if not k or k in seen or len(seen)>=12:return k
            text=None if original else replacements[lang].get(k)
            text=text or native['translations'][lang].get(k,{}).get('text') or k
            match=re.fullmatch(r'\$([\w.-]+)\$',text)
            return resolve(lang,match[1],seen|{k}) if match else text
        return {lang:resolve(lang,key,set()) for lang in languages}

    for path,key in titles.items():
        tag,eq=path.split('/')
        stages[eq][tag].update(production=lookup(key),key=key)
    tags={d['game_tag'] for d in state['deployments'] if not d.get('deleted') and d.get('enabled',True)}
    cards=defaultdict(list)
    def add(eq,targets,row,pool=None):
        rule=row.get('rule',{})
        conditional=bool('*' in targets or any(rule.get(k) or (pool or {}).get(k) for k in
                         ('limit','ideologies','cultures','sub_units','exclude')) or row.get('project_unlock'))
        tags.update(targets)
        managed=enhanced and row.get('export_mode')=='managed'
        namekey=row.get('name_key')
        text=lookup(namekey) if namekey else dict(zh=row.get('name',''),en=row.get('en',''))
        cards[eq].append(dict(tags=sorted(targets),conditional=conditional,origin=row.get('origin',''),
                               uid=row.get('uid',''),entity=row.get('entity','') if pool is None else ' '.join(pool['models']),
                               name=text,key=namekey,linked=managed and row.get('design',{}).get('选模换名',True),
                               icon=row.get('icon',''),resource=row.get('icon_resource_uid') if row.get('icon') else None,
                               inherited=row.get('inherited_from','')))
    for row in audit:
        if row['export_mode']=='managed':add(row['equipment'],recipients(row['rule']),row)
    pools=plan['原生池']
    nonmanaged=[r for r in audit if r['export_mode']!='managed']
    for pool,row in zip(pools,[{}]*(len(pools)-len(nonmanaged))+nonmanaged,strict=True):
        if pool.get('models'):
            add(pool['equipment'],set(pool.get('countries') or ['*']),row,pool)
    restriction=policy(state) if multi else None
    scope=controls.get('filter_scope','imported') if advanced and not (restriction or {}).get('extended') else 'imported'
    sources=[key for key in ('hide_host','hide_official') if enhanced and controls.get('filter_enabled',True) and controls.get(key,True)]
    tags=sorted(tags-{'*','GEN',''}) or ['*']
    equipment=[]
    for eq in sorted(set(tiers)|set(cards)):
        tier=tiers.get(eq,{})
        tech=tier.get('technology','')
        decisions=restriction['decisions'].get(eq,[]) if restriction else []
        reasons=sorted({d['reason'] for d in decisions if d['reason']!='eligible'})
        if restriction and not decisions:reasons=['unknown']
        national={tag:lookup(tag+'_'+eq,True) for tag in tags
                  if any(tag+'_'+eq in native['translations'][lang] for lang in languages)}
        equipment.append(dict(national=national,eq=eq,technology=tech,role=tier.get('name',''),year=tier.get('year'),
            reasons=reasons,decisions=decisions,cards=cards[eq],stages=stages[eq],
            research=lookup(tech),original=lookup(tech,True),type=lookup(eq),base=lookup(eq,True),
            changed=[k for k in (eq,tech) if k in replacements['zh'] or k in replacements['en']]))
    return dict(equipment=equipment,tags=tags,title_errors=problems,scope=scope,sources=sources,
                defaults=defaults,skipped=skipped,empty=advanced and not has_cards)
