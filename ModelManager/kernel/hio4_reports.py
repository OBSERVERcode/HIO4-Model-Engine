"""Read-only, path-free XLSX views of the current Studio project."""
import json
from pathlib import Path
from collections import defaultdict
from hio4_core import calculate_numbers

ROOT=Path(__file__).resolve().parents[1]
def index(rows,key):
    return {r[key]:r for r in rows if not r.get('deleted')}

def report_tabs(state,kind,language):
    en=language=='en'
    def l(zh,eng):return eng if en else zh
    def names(cols):return [l(*pair) for pair in cols]
    def yn(x):return l('是','Yes') if x else l('否','No')
    project=state['project']
    settings=project.get('model_import') or {}
    from hio4_tier_plan import project_plan
    schedule=project_plan(state) if kind=='routes' else {}
    nums=calculate_numbers(state)
    routes=index(state['routes'],'route_uid')
    families=index(state['families'],'family_uid')
    countries=index(state['countries'],'country_uid')
    def data(name):return json.loads((ROOT/'shared'/name).read_text('utf8'))
    from hio4_host_profiles import roles_by_id
    roles=roles_by_id(project)
    cats=data('position_categories.json')+project.get('classification_catalog',[])
    major_names={c['code']:c['name'] for c in cats}
    major_names.update(project.get('major_labels',{}))
    middle={(c['code'],sub['key']):sub['name'] for c in cats for sub in c.get('children',[])}
    by_model=defaultdict(list)
    for d in state['deployments']:
        if not d.get('deleted'):by_model[d['model_uid']].append(d)
    common=names([('编号','ID'),('来源国家','Country'),('中文名','Chinese name'),('英文名','English name'),('年份','Year'),('IV 型号系列','IV Model series'),('家族','Family')])
    fields=names([('军种','Branch'),('大类','Category'),('中类','Subcategory'),('游戏定位','Game role'),('现实定位','Catalog role'),('作者','Author'),('状态','Status')])
    links=names([('接收国家','Recipient'),('启用','Enabled'),('游戏定位','Game role'),('装备族','Archetype'),('方式','Method'),('触发','Trigger'),('首选默认','Preferred'),('源实体','Entity'),('模型 UUID','Model UUID'),('匹配策略','Matching mode'),('匹配科技年','Assigned year'),('匹配科技','Assigned technology'),('匹配装备','Assigned equipment'),('登记科技年','Recorded year'),('登记科技','Recorded tech'),('登记装备','Recorded equipment'),('登记母型','Recorded parent'),('登记精灵','Recorded sprite'),('登记视觉等级','Recorded VL'),('登记权重','Recorded weight'),('实际解锁项','Recorded unlock'),('隐藏科技','Recorded hidden tech'),('模型别名','Recorded alias'),('本地化键','Recorded loc key'),('来源记录','Source record')])
    header=common+(fields if kind=='classification' else links)
    result=[]
    models=index(state['models'],'model_uid')
    for uid,m in models.items():
        f=families.get(m.get('family_uid'))
        if f is None:continue
        tag=countries.get(f.get('country_uid'),{}).get('source_tag','')
        rec=m.get('registration_record') or {}
        route_ids=list(dict.fromkeys([m.get('route_uid') or f.get('route_uid')]+list(m.get('route_uids') or [])))
        assignments=[routes[k] for k in route_ids if k and k in routes] or [{}]
        r=assignments[0]
        role_id=m.get('reality_role') or f.get('reality_role')
        override=project.get('reality_position_overrides',{}).get(role_id,{})
        role={**roles.get(role_id,{}),**override} if role_id not in project.get('deleted_reality_ids',[]) else {}
        use_role=bool(role)
        major=role.get('major') if use_role else 'X'
        sub=role.get('subrange') if use_role else 'pending'
        year=m.get('first_service_year') or f.get('first_service_year')
        base=[nums.get(uid,''),tag,m.get('name_zh'),m.get('name_en'),year,
              f.get('series_name') or f.get('name_en'), f.get('series_family_label') or f.get('name_en')]
        pending=l('未分类','Unclassified')
        if kind=='classification':
            branch=project.get('major_branches',{}).get(major) or role.get('branch','')
            state_label=l('启用','Enabled') if m.get('enabled') else l('停用','Disabled')
            if m.get('host_unmapped'):state_label=l('当前宿主未映射','Unmapped for this host')
            elif not role:state_label=pending
            elif not m.get('enabled') and rec.get('类别')=='待核对':state_label=l('待核对','Review')
            elif rec.get('类别')=='海军通用池':state_label=l('海军通用池','Shared naval pool')
            elif not m.get('enabled') and rec.get('类别')=='海军国家池':state_label=l('海军国家池','Naval pool')
            result.append(base+[(branch if en else {'land':'陆军','air':'空军','navy':'海军','sea':'海军'}.get(branch,branch)),
                major_names.get(major,major) or pending,(role.get('group') if use_role else middle.get((major,sub),sub)) or pending,
                ' / '.join(x.get('name') or pending for x in assignments),role.get('name',''),m.get('author'),state_label])
            continue
        for d in by_model.get(uid) or [{}]:
            recipient=d.get('game_tag') or m.get('recipient_tag','')
            original={a['record']['定位']:a['record'] for a in reversed(m.get('original_registrations',[]))}
            for target in assignments:
                rec=original.get(target.get('archetype'),m.get('registration_record') or {})
                method=settings.get('method') or target.get('kind','')
                if rec.get('类别')=='海军通用池':
                    method='default_pool'
                    recipient='default'
                elif target.get('branch') in ('navy','sea') or rec.get('类别')=='海军国家池':method='country_pool'
                elif not target:method=''
                trigger=settings.get('trigger','') if method in ('auxiliary','hybrid') else ''
                if trigger=='event':trigger+=' / '+settings.get('event_timing','startup')
                pick=schedule.get((uid,'GEN' if method=='default_pool' else recipient,target.get('archetype')),{})
                for slot in pick.get('registrations') or (pick,):
                    result.append(base+[recipient,yn((m.get('enabled') or method=='default_pool') and d and d.get('enabled',True)),target.get('name') or pending,
                        target.get('archetype'),method,trigger,yn(m.get('preferred_default') and target.get('route_uid')==m.get('route_uid')),m.get('source_entity'),uid,slot.get('mode'),slot.get('year'),slot.get('technology'),slot.get('equipment')]+
                        [rec.get(k,'') for k in ('科技年','科技','具体装备','母型','sprite','视觉等级','weight','实际解锁项','隐藏科技','新别名','本地化键','原登记或文件及行号')])
    # Stable within-country ordering comes from the kernel's catalog order.
    result.sort(key=lambda r:(r[1]!='GEN',r[1] or ''))
    tabs={l('分类','Classification') if kind=='classification' else l('模型链路','Model routes'):[header,*result]}
    if kind=='routes':
        ic=names([('编号','ID'),('接收国家','Recipient'),('中文名','Chinese name'),('英文名','English name'),('年份','Year'),('装备族','Archetype'),('具体装备','Equipment'),('图标相对路径','Relative icon path'),('启用','Enabled'),('入池','In pool'),('底盘默认','Default on chassis'),('池权重','Pool weight'),('图标权重','Icon weight'),('模型 UUID','Model UUID')])
        icon_rows=[]
        for i in state['icons']:
            uid=i.get('model_uid','')
            if i.get('deleted') or (uid and uid not in models):continue
            m=models.get(uid,{})
            rel=i.get('relative_path','')
            if Path(rel).is_absolute():rel=Path(rel).name
            icon_rows.append([nums.get(uid,''),i.get('game_tag'),m.get('name_zh'),m.get('name_en'),i.get('service_year'),i.get('archetype'),i.get('equipment'),rel,yn(i.get('enabled',True)),yn(i.get('add_to_pool')),yn(i.get('default_for_chassis')),i.get('weight'),i.get('icons_weight'),uid])
        order={uid:i for i,uid in enumerate(models)}
        tabs[l('图标链路','Icon routes')]=[ic,*sorted(icon_rows,key=lambda r:(r[1]!='GEN',r[1] or '',order.get(r[-1],len(order))))]
    return tabs

