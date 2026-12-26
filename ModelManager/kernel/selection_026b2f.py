"""B-2f per-Mod source policy, explicit allowances and inheritance equivalences."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import json
import re
from plugin_controls import compile_controls, source_table


def token(parts):
    return sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:24]


def selection(files, bindings, plan, project, *, tier_policy=None, source_data=None):
    controls = project.get('plugin_controls', {})
    settings = compile_controls(project)
    table, warnings = source_table(project) if source_data is None else (source_data, [])
    if warnings:
        raise ValueError(' / '.join(warnings))
    first, *hosts = table.splitlines()
    hide_host, hide_official = first.split('\t')
    # Use the same official catalog as the pinned game adapter. The game DLL
    # receives the actual lists and does not need access to this development file.
    catalog = Path(__file__).resolve().parents[2]/'HIO4_Dual_Probe/v019/plugin/stock_models.inc'
    official = set(re.findall(r'\{"([^"]+)",\d+\}', catalog.read_text('ascii')))
    if not official:
        raise ValueError('无法读取官方模型索引')
    records = set()
    if hide_host == '1':
        records.update(('H', name) for name in hosts)
    if hide_official == '1':
        records.update(('O', name) for name in official.difference(hosts))
    # Preserve the exact recipient lists, including default, group and
    # conditional assignments, from the final profile compiler.
    stamp, *owners = files['hio4/owners.tsv'].splitlines()
    lookup = defaultdict(list)
    for r in bindings:
        if r['export_mode'] == 'managed':
            lookup[f"H4M_H4X_{r['origin']}_{r['alias']}_{r['equipment']}_entity"].append(r)
    groups = defaultdict(dict)
    allow = set()

    def include(tag, eq, key, row=None, parent=None):
        item = tag, eq, key
        allow.add(item)
        if row is None:
            return
        root = row.get('inherited_from') or eq
        group = (tag, row['origin'], row['model_uid'], parent or row['entity'], root)
        groups[group][item] = bool(row.get('inherited_from'))

    for line in owners:
        tag, profile = line.split()
        for card in files['hio4/'+profile+'.tsv'].splitlines():
            eq, _, _, key, *_ = card.split('\t')
            candidates = lookup[key]
            if not candidates:
                raise ValueError('无法追溯登记型号 '+key)
            # Merge only when the originating assignment can be proven.
            valid = [r for r in candidates if tag in r['rule'].get('countries','').split()]
            chosen = valid or candidates
            include(tag, eq, key, chosen[0] if len(chosen)==1 else None)

    native = [r for r in bindings if r['export_mode'] != 'managed']
    pools = plan['原生池']
    offset = len(pools)-len(native)
    for i, pool in enumerate(pools):
        row = native[i-offset] if i>=offset else None
        eq = pool['equipment']
        for tag in pool.get('countries') or ['*']:
            for parent in pool.get('models', []):
                key = parent
                if row and row.get('inherited_from'):
                    key = f"H4F_{tag}_{eq}_{sha256(parent.encode()).hexdigest()[:16]}_entity"
                include(tag, eq, key, row, parent)

    merge = {}
    if controls.get('division_merge', True):
        for group, members in groups.items():
            if len(members)<2 or not any(members.values()):
                continue
            for item in members:
                if merge.setdefault(item, token(group)) != token(group):
                    raise ValueError('一个实体对应多组继承规则')
    for item in allow:
        records.add(('K', *item, merge.get(item, '-')))
    if any(not value or len(value.encode())>512 or any(c.isspace() for c in value)
           or '\0' in value for entry in records for value in entry):
        raise ValueError('模型过滤表存在不可用的标识')
    scope = controls.get('filter_scope','imported')
    if tier_policy is not None:
        if tier_policy['extended']:scope='imported'
        records.update(('E',eq) for eq in tier_policy['eligible'])
    payload = ''.join('\t'.join(entry)+'\n' for entry in sorted(records))
    marker = 'H4X_F_'+token([stamp,scope,hide_host,hide_official,payload])
    for path, value in list(files.items()):
        if stamp in value:
            files[path] = value.replace(stamp,marker)
    policy = f'B2F1\t{marker}\t{scope}\t{hide_host}\t{hide_official}\t{len(records)}\n'+payload
    if len(policy.encode())>8388608 or len(records)>100000:
        raise ValueError('模型过滤表超出限制')
    if tier_policy is not None:
        # F3 still loads models, defaults, and deduplication. Never let it apply
        # an unrestricted hide rule when the author explicitly excludes tiers.
        files['hio4/selection_scoped.tsv'] = 'F5E1'+policy[4:]
        keep = ''.join(line+'\n' for line in payload.splitlines() if line.startswith('K\t'))
        policy = f'B2F1\t{marker}\timported\t0\t0\t{len(allow)}\n'+keep
    files['hio4/selection.tsv'] = policy
    files['hio4/buttons.ini'] = settings['buttons']
    files['hio4/model_filter.ini'] = settings['filter026']
    if hide_host == hide_official == '0':
        files['hio4/model_filter.ini'] = 'mode=off\nsource=managed\nicons=keep'
    return dict(scope=scope, keep=len(allow), groups=len(set(merge.values())), aliases=len(merge))
