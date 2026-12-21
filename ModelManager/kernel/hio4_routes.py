def resolve_route(route):
    return dict(route,adapter="plugin",configuration_status="ready" if route.get("archetype") else "missing_fields")

def inspect_route(route):
    return {**route,"evidence":"按科技档位绑定插件候选，不生成辅助装备。"}

def verify_position(route, state, extra_roots=()):
    import json
    from pathlib import Path
    registry=json.loads((Path(__file__).resolve().parents[1]/'shared/official_registry.json').read_text('utf-8'))
    key=route.get('archetype')
    found=next((r for r in registry if r['name']==key),None)
    if found is None and route.get('branch') in ('land', 'air') and key:
        from hio4_named_routes import NamedRouteDiscovery, source_roots, KEY
        if not KEY.fullmatch(key):
            raise ValueError('装备族键包含无效字符')
        definition_root = route.get('definition_root')
        if definition_root and not (Path(definition_root) / 'common/units').is_dir():
            raise ValueError('所选来源目录缺少 common/units')
        if (settings := state['project'].get('model_import')) is not None and state['project'].get('game_root'):
            from hio4_model_import import EquipmentHost, import_settings
            host = EquipmentHost(state['project']['game_root'], import_settings(settings))
            report = host.model_binding(key, route.get('parent'), route.get('sprite'))
            if report is not None:
                duplicate = any(r['route_uid'] != route.get('route_uid') and r.get('archetype') == key and
                                r.get('named_template') for r in state['routes'])
                if duplicate:
                    raise ValueError('此装备族已有具名模板，请编辑已有定位')
                result = {**route, 'kind': 'auxiliary', 'named_discovery': report,
                          'definition_verified': True, 'definition_kind': 'archetype',
                          'definition_source': report['definition_source'],
                          'named_template': None if report.get('issue') else report}
                if not report.get('issue'):
                    result.update(parent=report['parent'], sprite=report['sprite'])
                return result
        discovery = NamedRouteDiscovery(source_roots(state, [*extra_roots, definition_root]))
        if discovery.family_for(key) not in (None, key):
            raise ValueError('请选择装备族作为定位，在父型号中填写具体底盘')
        if discovery.family_for(key) == key:
            if any(r['route_uid'] != route.get('route_uid') and r.get('archetype') == key and r.get('named_template')
                   for r in state['routes']):
                raise ValueError('此装备族已有具名模板，请编辑已有定位')
            overrides = {}
            for line in (route.get('module_overrides') or '').splitlines():
                if not line.strip():
                    continue
                slot, _, module = (item.strip() for item in line.partition('='))
                if not KEY.fullmatch(slot) or not KEY.fullmatch(module) or slot in overrides:
                    raise ValueError('每行填写一个唯一的 模块槽位 = 模块代码')
                overrides[slot] = module
            report = discovery.discover(key, route.get('parent'), route.get('sprite'), overrides)
            result = {**route, 'kind':'auxiliary', 'named_discovery':report, 'named_template':None,
                      'definition_verified':True, 'definition_kind':'archetype',
                      'definition_source':str(discovery.equipment[key][0][2])}
            if report.get('parent'):
                result['parent'] = report['parent']
            if report.get('sprite'):
                result['sprite'] = report['sprite']
            if not report.get('issue'):
                result['named_template'] = report
            return result
    if found is None:
        from hio4_game import scan_equipment
        roots=[Path(state['project'].get('game_root') or '')]+[Path(s['root_path']) for s in state['sources'] if s.get('root_path') and s.get('kind') in ('mod','workshop')]
        found=next((r for r in scan_equipment([p for p in roots if (p/'common/units/equipment').is_dir()]) if r['name']==key),None)
    if found is None:raise ValueError('装备键未在游戏或已登记 Mod 代码中找到，不能登记链路')
    if found.get('definition_kind')=='equipment' or (found.get('wrapper')!='duplicate_archetypes' and found.get('fields',{}).get('archetype') and found.get('fields',{}).get('is_archetype')!='yes'):
        raise ValueError('请选择装备族或角色入口，不使用单项科技型号')
    return {**route,'definition_verified':True,'definition_source':found['source']}



def validate_template_fields(route):
    """Keep host metadata consistent without calling the retired compiler."""
    import re
    role=route.get('archetype')
    if not role or not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',role):
        raise ValueError('装备定位 ID 无效：'+str(role))
    template=route.get('named_template') or {}
    for key in ('parent','sprite'):
        if route.get(key) and template.get(key) and route[key]!=template[key]:
            raise ValueError(f'{role} 的 {key} 与已登记的装备定义不一致')

