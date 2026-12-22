"""Effective attach edges are scoped to one mounted source. Never infer new sockets."""
import hashlib
import json
import re
from collections import defaultdict
from hio4_source_graph import declaration_signature, file_digest, file_stamp

POSE = re.compile(r'_(long_idle|idle|left|right)_entity$', re.I)


def has_entry(row):
    return bool(row.get('entry_category') == 'independent_entry' or
                row.get('auxiliary_refs') or any(row.get(k) for k in ('memberships','entry_confirmation','plugin_card',
                                         'original_routes','special_projects','card_entry','registration_group')) or
                any(x.get('kind') == 'graphic_db.models' for x in row.get('source_relinks', [])))


def organize(rows, explicit=None):
    """Keep every original endpoint. One node per entity, many incoming socket references."""
    owners = defaultdict(set)
    for row in rows:
        for link in row.get('attachments', []):
            owners[link['target']].add(row['entity'])
    # Keep unattached action sets available. A lexical suffix alone is never
    # evidence: require the same effective mesh with several distinct poses,
    # or a resolved path in the small-arms resource tree.
    poses=defaultdict(set)
    for row in rows:
        if row.get('pdxmesh') and (pose:=POSE.search(row['entity'])):
            poses[row['pdxmesh']].add(pose[1])
    nodes = []
    groups = {}
    for row in rows:
        name = row['entity']
        count = len(owners.get(name, ()))
        direct = has_entry(row) or name == explicit
        pose = POSE.search(name)
        path = row.get('classification',{}).get('mesh','').lower()
        action_set = pose and (len(poses.get(row.get('pdxmesh'),())) >= 2 or '/small_arms/' in path)
        links = row.get('attachments', [])
        component = bool(count or (action_set and not links and not direct))
        if not (component or links or row.get('component_only')):
            continue
        row.update(requires_attach_choice=False, component_only=component and not direct,
                   component_users=count, independent_registration=direct)
        row['category'] = ('component' if row['component_only'] else
                           'assembly' if links else 'independent_entry')
        row['default_selected'] = not row['component_only'] and row['status']=='resolved'
        if not component:
            continue
        c = row.get('classification', {})
        node = dict(entity=name, owners=count, standalone=direct, status=row['status'],
                    role=c.get('role'), country=c.get('country') or c.get('entity_tag'),
                    source=row.get('source'), mesh=row.get('pdxmesh'), path=c.get('mesh'),
                    issues=row.get('issues', []), links=links)
        # Same weapon, different action declarations. Preserve exact entities and sockets.
        if pose and row.get('pdxmesh'):
            key = (row['pdxmesh'], node['country'])
            node.update(group=groups.setdefault(key,len(groups)+1), pose=pose[1])
        nodes.append(node)
    return nodes


def assembly_key(row, graph):
    """Repeated imports only. Include effective descendants, materials and animation bytes."""
    if (not row.get('attachments') or row.get('component_only') or row['status']!='resolved'
            or row.get('plugin_card') or row.get('entry_confirmation')
            or row.get('classification',{}).get('conflicts')):
        return
    try:
        result = graph.resolve({'entity':row['entity']}, reference_only=True)
        if result['status'] != 'resolved':
            return
        definitions = [(d['kind'], d['name'], declaration_signature(d['nodes']))
                       for d in result['declarations']]
        files = sorted((f['relative'], file_digest(*file_stamp(f['path'])).hex())
                       for f in result['files'])
        evidence = [row.get(k) for k in ('memberships','original_routes','source_relinks',
                                         'special_projects','special_modules','relation')]
        payload = [definitions,files,evidence]
        return hashlib.sha256(json.dumps(payload,sort_keys=True,default=str).encode()).hexdigest()
    except (OSError,KeyError,ValueError):
        return
