"""Keep explicit game bindings apart from the shared physical model catalog."""
from copy import deepcopy
import json

# Names, recipients, service dates and role classifications remain shared.
# Equipment overrides and native scripts can mention keys from one host only.
EXACT = ('equipment','native_models','native_icons','sub_units','limit')


def is_specific(rule):
    return any(rule.get(key) for key in EXACT)


def switch(state, old, new):
    project = state['project']
    if old == new:
        return
    # Store only overrides. A missing entry means derive from reality + year.
    profiles = project.setdefault('host_links_027f', {})
    outgoing = {'bindings':{}, 'rules':{}, 'native':project.get('cross_native','')}
    incoming = profiles.get(new, {})
    def local_group(rule):
        # Raw header groups travel with that host's native script. Project groups
        # have their own shared definitions and do not need to be suspended.
        return any(k not in project.get('country_groups',{}) for k in (rule.get('groups') or '').split())
    def scoped(rule):
        return is_specific(rule) or local_group(rule)
    for d in state.get('deployments',[]):
        key = d['binding_uid']
        rule = d.get('cross') or {}
        if scoped(rule):
            outgoing['bindings'][key] = deepcopy(rule)
            # Preserve audience restrictions. Never broaden a gated deployment
            # when moving to a host where its trigger is not known.
            if local_group(rule) or rule.get('sub_units') or rule.get('limit') or rule.get('mode','managed') != 'managed':
                d['cross'] = {'enabled':False}
            else:
                d['cross'] = {k:v for k,v in rule.items() if k in
                              ('enabled','mode','ideologies','cultures','countries','exclude','groups')}
        elif any(key in p.get('bindings',{}) for p in profiles.values()):
            outgoing['bindings'][key] = deepcopy(rule)
        if key in incoming.get('bindings',{}):
            d['cross'] = deepcopy(incoming['bindings'][key])
    for model in state['models']:
        uid = model['model_uid']
        rules = model.get('cross_rules',[])
        if any(scoped(r) for r in rules) or uid in incoming.get('rules',{}):
            outgoing['rules'][uid] = deepcopy(rules)
            model['cross_rules'] = deepcopy(incoming.get('rules',{}).get(uid,
                                             [r for r in rules if not scoped(r)]))
    profiles[old] = outgoing
    if outgoing['native'] or incoming.get('native'):
        project['cross_native'] = incoming.get('native','')


def snapshots(stage, state, bindings, options):
    """Read-only author reports. SQLite is the editable source of truth."""
    from hio4_host_profiles import host
    project = state['project']
    families = {f['family_uid']:f for f in state['families']}
    catalog = {}
    for m in state['models']:
        if m.get('deleted'):
            continue
        family = families.get(m.get('family_uid'),{})
        catalog[m['model_uid']] = dict(
            entity=(m.get('source_recipe') or {}).get('entity') or m.get('source_entity'),
            role=m.get('reality_role') or family.get('reality_role'),
            additional_roles=m.get('additional_roles',[]), family=m.get('family_uid'),
            name_zh=m.get('name_zh'),name_en=m.get('name_en'),year=m.get('first_service_year'))
    rows = [{field:r.get(field) for field in ('model_uid','origin','technology','equipment','weight',
             'rule','inherited_from','export_mode','icon')} for r in bindings]
    # Never include local cover or destination paths in the reports.
    settings = {key:options.get(key) for key in ('name','version','author','scope','mode',
                                                 'standalone','installer','instructions')}
    settings['name_template_version']=2
    settings['plugin_controls'] = project.get('plugin_controls',{})
    for key in ('interface_name_formats','interface_name_follow'):
        settings[key]=project.get(key,{})
    settings['tier_preferences'] = project.get('tier_preferences',{}).get(host(project),{})
    for name, data in [('model_catalog',catalog),('host_links',dict(host=host(project),bindings=rows)),
                       ('export_settings',settings)]:
        (stage/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2,sort_keys=True),'utf8')
