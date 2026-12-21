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


def apply_confirmed(state, roots, path=CATALOG, *, scanned=()):
    """Never run on project load, save, merge, host switch or individual edits."""
    stats = dict(applied=0, changed=0, missing_role=0, different_asset=0, ambiguous=0)
    if not path.is_file():return stats
    data = json.loads(path.read_text('utf-8-sig'))
    if data.get('version') != 1:raise ValueError('不支持的现实型号知识库版本')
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
        exact = [(r,f) for r,f in items if signature and r['material']==signature and f['country']==tag]
        if not exact:
            stats['different_asset'] += 1
            continue
        if len({r['role'] for r,_ in exact}) != 1:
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
        m.setdefault('classification_record', {})['knowledge'] = trace
        m.update(reality_role=role, role_origin='ai_review')
    return stats
