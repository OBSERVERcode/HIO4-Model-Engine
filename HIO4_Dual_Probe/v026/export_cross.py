"""Compile sharing rules to native graphic_db pools and a matching UI registry."""
from collections import defaultdict
from hashlib import sha256
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
CONTINENTS = {'europe', 'asia', 'africa', 'north_america', 'south_america', 'australia', 'middle_east'}
FILTERS = ('ideologies', 'cultures', 'sub_units')
TAG = r'[A-Z][A-Z0-9]{2}'
KEY = r'[A-Za-z0-9_]{1,72}'


def check(ok, message):
    if not ok:
        raise ValueError(message)


def token(value, pattern=KEY):
    check(isinstance(value, str) and re.fullmatch(pattern, value), f'Invalid key: {value!r}')
    return value


def names(values, pattern=KEY):
    check(isinstance(values, list) and values, 'Missing or empty list would broaden a native pool')
    result = {token(v, pattern) for v in values}
    check(len(result) == len(values), 'Duplicate list member')
    return result


def fields(obj, required, optional=()):
    check(isinstance(obj, dict) and set(required) <= obj.keys() <= set(required) | set(optional),
          f'Expected {required}, optional {optional}, got {obj!r}')


def label(value):
    check(isinstance(value, str) and value.strip() and len(value) <= 160 and
          not re.search(r'[\x00-\x1f"\\$]', value), 'Invalid display name')
    return value


def compile_rules(data):
    fields(data, ['models', 'deployments'], ['groups'])
    groups = data.get('groups', {})
    check(isinstance(groups, dict), 'groups must be an object')
    groups = {token(k): names(v, TAG) for k, v in groups.items()}
    models = data['models']
    check(isinstance(models, dict) and models, 'No models')
    for key, model in models.items():
        token(key)
        fields(model, ['origin', 'entity', 'icon', 'zh', 'en'])
        token(model['origin'], TAG)
        token(model['entity'], r'[a-zA-Z0-9_]{1,150}_entity')
        token(model['icon'], r'gfx/[A-Za-z0-9_/.-]{1,230}\.dds')
        check('..' not in model['icon'] and '//' not in model['icon'], 'Invalid icon path')
        label(model['zh'])
        label(model['en'])
    check(isinstance(data['deployments'], list) and data['deployments'], 'No deployments')
    pools = defaultdict(lambda: defaultdict(list))
    aliases = {}
    identities = {}
    cards = defaultdict(list)
    for row in data['deployments']:
        fields(row, ['model', 'equipment', 'priority'], ['countries', 'groups', 'exclude', 'scope', *FILTERS])
        mid = token(row['model'])
        check(mid in models, f'Unknown model {mid}')
        model = models[mid]
        eq = token(row['equipment'])
        w = row['priority']
        check(type(w) is int and 100000 <= w <= 299999, 'Priority must be 100000..299999')
        if 'scope' in row:
            check(not {'countries', 'groups', 'exclude'} & row.keys(),
                  'Use explicit countries/groups for exclusions, never widen a native scope')
            scope = token(row['scope'])
            check(scope in CONTINENTS | {'default'}, f'Unsupported scope {scope}')
            roots = {scope}
        else:
            roots = names(row['countries'], TAG) if 'countries' in row else set()
            if 'groups' in row:
                for group in names(row['groups']):
                    check(group in groups, f'Unknown group {group}')
                    roots.update(groups[group])
            if 'exclude' in row:
                exclude = names(row['exclude'], TAG)
                check(exclude <= roots, 'Exclusion outside selected countries')
                roots -= exclude
            check(roots, 'No receiving countries')
        filters = ' '.join(k+' = { '+' '.join(sorted(names(row[k])))+' }' for k in FILTERS if k in row)
        # A shared identity is stable across countries, priority changes and sorting.
        code = 'H4X_'+model['origin']+'_'+mid+'_'+eq
        check(identities.setdefault(code, (mid, eq)) == (mid, eq), f'Conflicting generated alias {code}')
        alias = 'H4M_'+code+'_entity'
        aliases[code] = model
        weight = f'{w//100}.{w%100:02}'
        for scope in sorted(roots):
            pools[scope][eq].append(
                f'        pool = {{ weight = {weight} {filters} models = {{ {alias} }} icons = {{ {model["icon"]} }} }}')
        for owner in (['*'] if 'scope' in row else sorted(roots)):
            cards[owner].append((eq, -w, alias, model['icon']))

    # Only explicit recipients need a separate projection. Global/continent
    # entries are possibilities, never proof that the native conditions matched.
    profiles = {}
    index = []
    output = {}
    for country in sorted(cards):
        rows = cards[country] + (cards.get('*', []) if country != '*' else [])
        seen = set()
        lines = []
        for eq, neg, alias, icon in sorted(rows):
            for field in (neg, alias, icon.lower()):
                check((eq, field) not in seen, f'{country}/{eq}: duplicate priority, model or icon {field}')
                seen.add((eq, field))
            family = re.sub(r'_[0-9]+$', '', eq)
            lines.append(f'{eq}\t{family}\t{eq}\t{alias}\t{icon}\t{-neg}')
        content = '\n'.join(lines)
        key = profiles.setdefault(content, 'p'+str(len(profiles)))
        output[f'hio4/{key}.tsv'] = content
        index.append(country+'\t'+key)
    db = []
    for scope, entries in sorted(pools.items()):
        db.append(scope+' = {')
        for eq, rows in sorted(entries.items()):
            db.extend(['    '+eq+' = {', *sorted(rows), '    }'])
        db.append('}')
    output['gfx/interface/equipmentdesigner/graphic_db/zzzz_h4_cross.txt'] = '\n'.join(db)
    output['gfx/entities/zzzz_h4_cross.asset'] = '\n'.join(
        'entity = { clone = "'+m['entity']+'" name = "H4M_'+code+'_entity" }'
        for code, m in sorted(aliases.items()))
    stamp = 'H4X_'+sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()[:20]
    output['hio4/owners.tsv'] = '\n'.join([stamp, *index])
    output['hio4/buttons.ini'] = '[default]\nmodel = on\nvariant = on'
    output['hio4/designer_names.ini'] = 'follow.* = on\nprotect.* = off'
    output['hio4/model_filter.ini'] = 'mode=imported\nsource=managed\nicons=follow'
    for lang, field in [('english', 'en'), ('simp_chinese', 'zh')]:
        loc = [f'\ufeffl_{lang}:', f' H4_CROSS_26:0 "{stamp}"']
        for code, model in sorted(aliases.items()):
            for prefix in ('', 'H4_PICK_'):
                loc.append(f' {prefix}{code}:0 "{model[field]}"')
        output[f'localisation/replace/h4_cross_l_{lang}.yml'] = '\n'.join(loc)
    output['descriptor.mod'] = 'name="HIO4 | Cross-country 0.9.26"\nversion="0.9.26"\ntags={ "Graphics" }\nsupported_version="1.20.*"'
    return output


def export(data, dest):
    files = compile_rules(data)
    dest.mkdir(parents=True, exist_ok=False)
    for rel, text in files.items():
        path = dest/rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text+'\n', encoding='utf8', newline='\n')
    print('Native pools and registry:', dest, flush=True)


def bundle(data, dest):
    """Stage a local launcher descriptor and pointer alongside the DLL. No installation."""
    dest = dest.resolve()
    patch = dest/'mod/H4_Cross_026'
    descriptor = patch.with_suffix('.mod')
    pointer = dest/'plugins/HIO4Names/cross_26.txt'
    for f in (patch, descriptor, pointer):
        if f.exists():
            raise FileExistsError(f)
    export(data, patch)
    desc = (patch/'descriptor.mod').read_text('utf8')
    descriptor.write_text(desc+f'path="{patch.as_posix()}"\n', encoding='utf8')
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text((patch/'hio4').as_posix()+'\n', encoding='utf8')


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('input', type=Path)
    cli.add_argument('output', type=Path, help='New directory only')
    cli.add_argument('--bundle', action='store_true', help='Also stage .mod and cross_26.txt in a local package')
    args = cli.parse_args()
    (bundle if args.bundle else export)(json.loads(args.input.read_text('utf-8-sig')), args.output)
