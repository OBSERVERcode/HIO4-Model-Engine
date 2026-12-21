"""Use the B024 aircraft layout inside the multi-country B-2 export."""
from collections import defaultdict
from cross_language import assignments, require, V26


def aircraft_pools(data, pools):
    """Split only managed aircraft, keeping the game's conditions on both halves."""
    groups = defaultdict(list)
    for scope, row in pools:
        if 'plane_' in row['equipment']:
            groups[scope, row['equipment']].append(row)
        else:
            yield scope, row
    for (scope, eq), group in groups.items():
        icons = []
        for i, row in enumerate(sorted(group, key=lambda r: -r['priority'])):
            model = data['models'][row['model']]
            alias = 'H4M_H4X_' + model['origin'] + '_' + row['model'] + '_' + eq + '_entity'
            w = row['priority']
            iw = row.get('icon_priority', w)
            common = {k:row[k] for k in ('limit', *V26['FILTERS']) if k in row}
            common.update(equipment=eq, weight=f'{w//100}.{w%100:02}')
            pool = dict(common, models=[alias])
            if not i:
                pool['models_weight'] = '12000000'
            yield scope, pool
            if model['icon']:
                icons.append(dict(common, icons_weight=f'{iw//100}.{iw%100:02}', icons=[model['icon']]))
        for pool in icons:
            yield scope, pool


def separate_textures(data, bindings, roots):
    """As in 024, a second card with the same image gets a byte-identical private DDS."""
    used, copies, paths = {}, {}, {}
    for owner, row in sorted(assignments(data), key=lambda pair: (-pair[1]['priority'],pair[1]['model'])):
        eq, mid = row['equipment'], row['model']
        if 'plane_' not in eq:
            continue
        model = data['models'][mid]
        path = model['icon']
        if not path or mid in paths:
            continue
        if used.setdefault((owner, eq, path.lower()), mid) == mid:
            continue
        V26['token'](path, r'gfx/[A-Za-z0-9_/.-]{1,230}\.dds')
        require('..' not in path and '//' not in path, '图标路径无效')
        source = next((root/path for root in reversed(roots) if (root/path).is_file()), None)
        require(source is not None, '找不到已登记的飞机图标 '+path)
        with source.open('rb') as stream:
            require(stream.read(4)==b'DDS ', '飞机图标无效 '+path)
        dest = 'gfx/interface/equipmentdesigner/h4_b2_air/'+V26['token'](mid)+'.dds'
        require(not any((root/dest).exists() for root in roots), '飞机图标将覆盖宿主 '+dest)
        copies[dest] = source
        paths[mid] = dest
        model['icon'] = dest
    for row in bindings:
        mid = row.get('alias')
        if mid in paths:
            row['source_icon'] = row['icon']
            row['icon'] = paths[mid]
    return copies
