"""One project order for stored collections, snapshots and spreadsheet exports."""
import json
from pathlib import Path

def order_state(state):
    project=state['project'];order=project.get('classification_order',{})
    branches=['land','air','sea']
    if 'classification_order' in project:order['branches']=branches[:]
    major_order=list(dict.fromkeys(order.get('majors',[])+list('IVTAHS')))
    shared=Path(__file__).resolve().parents[1]/'shared'
    categories=json.loads((shared/'position_categories.json').read_text('utf8'))+project.get('reality_classification_catalog',[])+project.get('classification_catalog',[])
    branch_by_major={c['code']:c['branch'] for c in categories if c.get('branch')}
    branch_by_major.setdefault('M','air')
    overrides=project.get('major_branches',{})
    if not isinstance(overrides,dict) or any(code not in branch_by_major or branch not in branches for code,branch in overrides.items()):
        raise ValueError('大类所属军种无效')
    branch_by_major.update(overrides)
    # Branch grouping is presentation metadata, never a new route or numbering range.
    # Run after position revision stamping so a move cannot change mapping precedence.
    for route in state['routes']:
        if route.get('major_class') in overrides:route['branch']=overrides[route['major_class']]
    for field in ('classification_catalog','reality_classification_catalog'):
        for category in project.get(field,[]):
            if category['code'] in overrides:category['branch']=overrides[category['code']]
    def rank(major,sub=None):
        branch=branch_by_major.get(major,'unassigned')
        series=[r['key'] for r in project.get('numbering_plan',{}).get(major,[])]
        return (branches.index(branch) if branch in branches else len(branches),major_order.index(major) if major in major_order else len(major_order),series.index(sub) if sub in series else len(series))
    roles={r['id']:{**r,**project.get('reality_position_overrides',{}).get(r['id'],{})} for r in json.loads((shared/'reality_catalog.json').read_text('utf8'))+project.get('reality_catalog',[])}
    for role in project.get('reality_catalog',[]):
        major=roles.get(role['id'],role).get('major')
        if major in overrides:role['branch']=overrides[major]
    for role_id,override in project.get('reality_position_overrides',{}).items():
        major=roles.get(role_id,{}).get('major')
        if major in overrides:override['branch']=overrides[major]
    from hio4_host_profiles import roles_by_id
    roles=roles_by_id(project)
    families={f['family_uid']:f for f in state['families']}
    def placement(family,model=None):
        model=model or {}
        role=roles.get(model.get('reality_role') or family.get('reality_role'),{})
        return role.get('major') or 'X'
    state['routes'].sort(key=lambda r:rank(r.get('major_class'),r.get('subrange')))
    base={}
    for m in state['models']:
        if m.get('is_base') or m['family_uid'] not in base:base[m['family_uid']]=m
    from hio4_catalog_rules import chronology
    family_key,model_key=chronology(state)
    state['families'].sort(key=lambda f:(rank(placement(f,base.get(f['family_uid'])),f.get('subrange')),family_key(f)))
    state['models'].sort(key=model_key)
    state['models'].sort(key=lambda m:rank(placement(families.get(m['family_uid'],{}),m),families.get(m['family_uid'],{}).get('subrange')))
    for field in ('classification_catalog','reality_classification_catalog'):
        project.get(field,[]).sort(key=lambda c:rank(c['code']))
    project.get('reality_catalog',[]).sort(key=lambda r:rank(roles.get(r['id'],r).get('major')))
    return state
