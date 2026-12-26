"""Reviewed real-world roles, applied once on a fresh batch after the classifier."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path

from hio4_host_profiles import roles_by_id
from hio4_source_graph import file_digest, file_stamp, game_resource_path

CATALOG = Path(__file__).resolve().parents[1] / 'shared' / 'reality_knowledge.json'


def digest(data):
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':')).encode('utf8')).hexdigest()


def material_signature(inventory, roots, cache):
    """Hash the complete model and skin set, including mounted components."""
    parts = []
    for item in inventory.get('physical_files', ()):
        relative, _ = game_resource_path(item['relative'])
        if not relative.lower().endswith(('.mesh', '.dds', '.tga', '.png')):continue
        layer = item['layer']
        if not isinstance(layer, int) or not 0 <= layer < len(roots):return None
        key = (layer, relative)
        if key not in cache:
            # The scan graph has already applied DLC and layer precedence.
            path = Path(item.get('path') or roots[layer] / relative).resolve()
            if not path.is_relative_to(roots[layer]):return None
            cache[key] = file_digest(*file_stamp(str(path))).hex()
        parts.append((relative.casefold(), cache[key]))
    if not any(k.endswith('.mesh') for k,_ in parts):return None
    return digest([inventory.get('pdxmesh'), sorted(parts)])


def context_key(model, country):
    inv = model['source_inventory']
    c = inv.get('classification', {})
    return digest([model['source_entity'], country, c.get('mesh'), sorted(c.get('paint', [])),
                   sorted(model.get('reference_game_positions', [])), model.get('reality_role'),
                   c.get('role_by'), c.get('conflicts'), inv.get('attachments', []),
                   sorted(a['entity'] for a in inv.get('aliases', []))])


def apply_year(model, trace, entry, fact, dates):
    # Only the reviewed physical appearance and its original registration qualify.
    info=dates.get(fact['designation']) or {}
    year=info.get('year')
    if (not info.get('year_context') or info['year_context']!=fact['context']
            or info.get('year_material')!=entry['material']
            or type(year) is not int or not 1800<=year<=2200
            or not info.get('year_source') or not info.get('year_basis')):return
    family=model.get('pending_family',{})
    suggested=model.get('source_inventory',{}).get('suggested_year')
    if any(row.get('year_proof') or row.get('year_reference') or
           row.get('first_service_year') not in (None,'',suggested) for row in (model,family)):return
    proof=' · '.join(filter(None,(info.get('year_kind'),info['year_basis'])))
    trace.update(year=year,year_basis=proof,year_status=info.get('year_status'),year_source=info['year_source'])
    model.update(first_service_year=year,year_proof=proof,year_reference=info['year_source'])
    family['first_service_year']=year


def apply_confirmed(state, roots, path=CATALOG, *, scanned=()):
    """Never run on project load, save, merge, host switch or individual edits."""
    stats = dict(applied=0, changed=0, missing_role=0, different_asset=0, ambiguous=0)
    if not path.is_file():return stats
    data = json.loads(path.read_text('utf-8-sig'))
    if data.get('version') != 1:raise ValueError('不支持的现实型号知识库版本')
    years=path.with_name('designation_knowledge.json')
    dates=json.loads(years.read_text('utf-8-sig'))['records'] if years.is_file() else {}
    index = defaultdict(list)
    for entry in data['records']:
        for fact in entry['evidence']:
            index[fact['entity'], fact['context']].append((entry, fact))
    tags = {c['country_uid']:c['source_tag'] for c in state['countries']}
    roles = roles_by_id(state['project'])
    roots = [Path(p).resolve() for p in roots]
    cache = {}
    sources = {row['entity']:row for row in scanned}
    for m in state['models']:
        inv = m['source_inventory']
        if (m.get('deleted') or inv.get('plugin_card') or inv.get('component_only')
                or m.get('role_origin') not in (None,'local') or inv.get('status') != 'resolved'
                or m.get('source_mesh_override') or m.get('additional_roles')):continue
        tag = tags.get(m['pending_family'].get('country_uid'))
        items = index.get((m['source_entity'], context_key(m, tag)))
        if not items:continue
        try:
            signature = material_signature(sources.get(m['source_entity'],inv), roots, cache)
        except (KeyError,OSError,ValueError):
            signature = None
        exact = [(r,f) for r,f in items if signature and r['material']==signature and
                 (f.get('source_country', f['country']) == tag and (tag == 'GEN' or f['country'] == tag))]
        if not exact:
            stats['different_asset'] += 1
            continue
        if len({(r['role'], f['country'], bool(f.get('tentative'))) for r,f in exact}) != 1:
            stats['ambiguous'] += 1
            continue
        record, fact = exact[0]
        role = record['role']
        if role not in roles:
            stats['missing_role'] += 1
            continue
        stats['changed'] += int(m.get('reality_role') != role)
        stats['applied'] += 1
        trace = dict(id=record['id'], version=data['version'], role=role, previous=m.get('reality_role'),
                     designation=fact['designation'], reason=fact['reason'], reference=fact.get('reference',''))
        review = m.setdefault('classification_record', {})
        if tag == 'GEN' and fact.get('source_country') == 'GEN':
            from source_classification import register_tags
            country = fact['country']
            register_tags(state, [country])
            family = m['pending_family']
            family['country_uid'] = next(c['country_uid'] for c in state['countries'] if c['source_tag']==country)
            inv.setdefault('classification', {}).update(country=country, country_by='knowledge')
            trace.update(source_country=tag, country=country)
            if m.get('recipient_tag') in (None, '', 'GEN'):
                m['recipient_tag'] = country
            if fact.get('name_zh'):
                for row in (m, family):
                    row.update(name_en=fact['designation'], name_zh=fact['name_zh'])
            if len(exact)==1 and fact.get('series_name') and not any(
                    row.get('manual_series') or row.get('series_name') for row in (m, family)):
                for row in (m, family):
                    row.update(series_name=fact['series_name'], manual_series=True)
        if len(exact)==1:
            apply_year(m,trace,record,fact,dates)
        review['knowledge'] = trace
        if fact.get('tentative'):
            review.update(tentative=True, method='knowledge')
            m.update(reality_role=role, role_origin='local')
        else:
            review.pop('tentative', None)
            m.update(reality_role=role, role_origin='ai_review')
    return stats


def knowledge_library(data=None):
    """Read the shipped evidence and optionally attach a local, read-only baseline."""
    def read(name):
        return json.loads(CATALOG.with_name(name+'.json').read_text('utf-8-sig'))
    result=dict(version=1, designations=read('designation_knowledge')['records'],
                classifications=read('reality_knowledge')['records'],
                roles=read('reality_catalog'), appearances=read('appearance_reviews')['records'],
                resources=read('resource_reviews'), official=[], meshes=[])
    if data:
        from official_appearances import browse
        result.update(browse(Path(data)))
    return result
