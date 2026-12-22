"""Offer host production art as icon-only choices in the B-2 designer."""
from collections import defaultdict
import re
from cross_language import assignments, V26
from hio4_tier_plan import catalog, host
from utt_stages import valid_texture


def sprites(roots):
    effective = {}
    for root in roots:
        for f in sorted((root/'interface').rglob('*.gfx')):
            effective[f.relative_to(root).as_posix().lower()] = f
    result = {}
    for f in effective.values():
        body = re.sub(r'#.*','',f.read_text('utf-8-sig',errors='replace'))
        for key, tex in re.findall(r'(?i)\bname\s*=\s*"?([.\w-]+)"?\s*texturefile\s*=\s*"([^"]+)"',body):
            result[key.lower()] = tex.replace('\\','/')
    return result


def host_tiers(project):
    return {t['equipment']:t for route in catalog(host(project)).values()
            for t in route.get('tiers',[]) if t.get('equipment') and t.get('technology')}


def choices(project, data, roots, *, gfx=None, tiers=None):
    if gfx is None:gfx = sprites(roots)
    if tiers is None:tiers = host_tiers(project)
    groups = defaultdict(list)
    for tag, row in assignments(data):
        eq = row['equipment']
        if tag!='*' and any(k in eq for k in ('chassis','airframe','ship_hull')):
            groups[tag,eq].append(row)
    selected = []
    for (tag,eq), rows in sorted(groups.items()):
        tier = tiers.get(eq,{})
        base = tier.get('base') or eq
        names = [eq,base]
        # Production can use a country's named variant or the chassis, while
        # the research card may supply its own image.
        paths = {}
        for code in dict.fromkeys(names+[tier.get('technology')]):
            if not code:
                continue
            for variant in ('uttnh_named_'+code,code):
                for prefix in (tag+'_',''):
                    key = ('GFX_'+prefix+variant+'_medium').lower()
                    path = gfx.get(key)
                    if path and valid_texture(roots,path):
                        paths.setdefault(path.lower(),(path,key))
                        break
        if not paths:
            selected.append(dict(tag=tag,equipment=eq,status='unresolved'))
        for path,key in paths.values():
            seen = set()
            for row in rows:
                predicates = {k:row[k] for k in ('limit',*V26['FILTERS']) if k in row}
                token = repr(predicates)
                if token in seen:
                    continue
                seen.add(token)
                existing = any(data['models'][r['model']]['icon'].lower()==path.lower() and
                               all(k not in r or r[k]==predicates.get(k) for k in ('limit',*V26['FILTERS']))
                               for r in rows)
                selected.append(dict(tag=tag,equipment=eq,path=path,key=key,conditions=predicates,
                                     status='existing' if existing else 'add'))
    return selected


def install_choices(plan, selected):
    lines = set()
    for choice in selected:
        if choice['status']!='add':
            continue
        tag, eq, tex = choice['tag'],choice['equipment'],choice['path']
        plan['原生池'].append(dict(countries=[tag],equipment=eq,icons=[tex],weight='1.00',
                                  icons_weight='1.00',**choice['conditions']))
        lines.add('\t'.join((tag,eq,tex)))
    return '\n'.join(sorted(lines))
