"""B-2 profiles keep 3D identity independent of icon availability and reuse."""
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
import json
import re

from plugin_export import card_id, config
from cross_language import V26, require


def model_first(plan, bindings, state):
    """Upgrade only explicitly requested managed cards, never deliberate native pools."""
    data = plan['跨国']
    native = [r for r in bindings if r['export_mode'] != 'managed']
    pools = plan['原生池']
    offset = len(pools) - len(native)
    require(offset >= 0, '原生池与型号数量不一致')
    keep = pools[:offset]
    for row, pool in zip(native, pools[offset:]):
        eq = row['equipment']
        require(eq == pool['equipment'], '原生池与型号次序不一致')
        if row['rule'].get('mode', 'managed') != 'managed' or not row['fallback_reason']:
            keep.append(pool)
            continue
        require(pool.get('models') == [row['entity']], '自动降级的模型与实体不一致 ' + eq)
        icon = '' if row['icon_issue'] else row['icon']
        identity = (row['uid'], row['model_uid'], row['name'], row['en'], icon, row['entity'])
        if row.get('name_key'):
            identity += (row['name_key'],)
        mid = card_id(json.dumps(identity, ensure_ascii=False))
        model = dict(origin=row['origin'], entity=row['entity'], icon=icon, zh=row['name'], en=row['en'])
        require(data['models'].setdefault(mid, model) == model, '型号标识冲突 ' + eq)
        # Copy the compiled audience/limit, including exclusions and runtime predicates.
        target = {key: pool[key] for key in ('scope','groups','countries','exclude','limit',*V26['FILTERS'])
                  if key in pool}
        design = row.get('design', {})
        policy = config(state, '*', eq).get('cross_names')
        if policy:
            switches = ('选模换名', '保护输入', '覆盖原版型号名')
            require(isinstance(policy, dict) and all(type(policy.get(k)) is bool for k in switches),
                    eq + ' 的跨国名称规则无效，请重新设置')
            design = row['design'] = {**design, **{k:policy[k] for k in switches}}
        target.update(model=mid, equipment=eq, country_first=True,
                      priority=priority(row['weight'], eq))
        if not icon or not design.get('选模换图', True):
            target['link'] = False
        if icon and row.get('separate_icon'):
            target['icon_priority'] = priority(row['iconWeight'], eq)
        for key, field in [('选模换名','follow'), ('保护输入','protect'), ('覆盖原版型号名','override_name')]:
            if key in design:
                target[field] = design[key]
        if row.get('name_key'):
            target['name_key'] = V26['token'](row['name_key'], r'[a-zA-Z0-9_]{1,160}')
        data['deployments'].append(target)
        row.update(alias=mid, export_mode='managed', icon=icon, fallback_reason=row['icon_issue'])
    plan['原生池'] = keep


def priority(value, equipment):
    units = Decimal(str(value)) * 100
    require(100000 <= units <= 299999 and units == int(units),
            equipment + ' 的联动权重须在 1000.00 到 2999.99 之间且最多两位小数')
    return int(units)


def compile_profiles(data):
    """Serialize resolved B-2 cards. '-' is the absent texture field, never a game path."""
    token, label = V26['token'], V26['label']
    aliases, cards = {}, defaultdict(list)
    for row in data['deployments']:
        model = data['models'][row['model']]
        eq, priority = token(row['equipment']), row['priority']
        require(100000 <= priority <= 299999, '模型权重超出范围 ' + eq)
        origin = token(model['origin'], V26['TAG'])
        token(model['entity'], r'[a-zA-Z0-9_]{1,150}_entity')
        icon = model['icon']
        if icon:
            token(icon, r'gfx/[A-Za-z0-9_/.-]{1,230}\.dds')
            require('..' not in icon and '//' not in icon, '图标路径无效')
        code = 'H4X_' + origin + '_' + token(row['model']) + '_' + eq
        require(aliases.setdefault(code, model) == model, '实体标识冲突 ' + code)
        for country in row.get('countries', ['*']):
            cards[country].append((eq, -priority, 'H4M_'+code+'_entity', icon or '-'))

    stamp = 'H4X_' + sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:20]
    files = {
        'descriptor.mod': 'name="HIO4 | B-2"\nversion="0.9.26-B-2"\ntags={ "Graphics" }\nsupported_version="1.20.*"',
        'hio4/buttons.ini': '[default]\nmodel = on\nvariant = on',
        'hio4/designer_names.ini': 'follow.* = on\nprotect.* = off',
        'hio4/model_filter.ini': 'mode=imported\nsource=managed\nicons=follow',
        'gfx/entities/zzzz_h4_cross.asset': '\n'.join(
            'entity = { clone = "' + m['entity'] + '" name = "H4M_' + code + '_entity" }'
            for code, m in sorted(aliases.items())),
    }
    index, profiles = [stamp], {}
    for country in sorted(cards):
        lines, seen = [], set()
        entries = cards[country] + (cards.get('*', []) if country != '*' else [])
        for eq, neg, alias, icon in sorted(entries):
            for field in (neg, alias):
                require((eq, field) not in seen, f'{country}/{eq} 模型或权重重复 {field}')
                seen.add((eq, field))
            family = re.sub(r'_[0-9]+$', '', eq)
            lines.append('\t'.join((eq, family, eq, alias, icon, str(-neg))))
        content = '\n'.join(lines)
        key = profiles.setdefault(content, 'p'+str(len(profiles)))
        files['hio4/'+key+'.tsv'] = content
        index.append(country + '\t' + key)
    files['hio4/owners.tsv'] = '\n'.join(index)
    for lang, field in [('english','en'), ('simp_chinese','zh')]:
        loc = [f'\ufeffl_{lang}:', f' H4_CROSS_26:0 "{stamp}"']
        for code, m in sorted(aliases.items()):
            for prefix in ('', 'H4_PICK_'):
                loc.append(f' {prefix}{code}:0 "{label(m[field])}"')
        files[f'localisation/replace/h4_cross_l_{lang}.yml'] = '\n'.join(loc)
    return files
