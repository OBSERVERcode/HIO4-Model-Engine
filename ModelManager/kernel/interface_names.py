"""Read the host's localisation keys for the current catalogue, without exporting game text."""
import re
from native_fields import roots

KEY=re.compile(r'^\s*([^\s:#]+):\s*\d*\s*"((?:\\.|[^"\\])*)"')


def role_candidates(t,dup):
    role=t['role']
    if 'chassis' in role:
        for kind in dup.get('types',[]):
            if kind in ('artillery','anti_air','anti_tank','rocket','flame','amphibious'):
                yield 'tank_designer_'+kind
        yield 'tank_designer_'+role
    if 'airframe' in role:yield 'plane_designer_'+role
    if 'ship_hull' in role:yield 'ship_designer_'+role
    yield role


def name_keys(t,native):
    entry=native['equipments'].get(t['equipment'],{})
    dup=native['duplicate_archetypes'].get(t['role'],{})
    prefill=entry.get('derived_variant_name') or entry.get('variant_name')
    if not entry and dup:
        for rule in dup.get('rules',[]):
            pair=re.search(r'find_and_replace\s*=\s*\{\s*"?([\w.-]+)"?\s+"?([\w.-]+)"?',rule)
            if pair and pair[1] in t['equipment']:
                prefill=t['equipment'].replace(pair[1],pair[2],1)
                break
    return dict(roles=list(role_candidates(t,dup)),prefill=prefill or '')


def dictionary(project,tiers,native):
    wanted=set()
    for t in tiers.values():
        meta=t['names']=name_keys(t,native)
        wanted.update([t['technology'],t['technology']+'_desc',t['equipment'],meta['prefill'],*meta['roles']])
    wanted.discard('')
    # National prefill aliases often point to the legacy equipment key.
    wanted.update(k.replace('_chassis_', '_equipment_') for k in list(wanted) if '_chassis_' in k)
    wanted.update(k+'_short' for k in list(wanted))
    sources=tuple(roots(project))
    out={}
    for lang,folder in [('zh','simp_chinese'),('en','english')]:
        table={}
        for src,root in sources:
            base=root/'localisation'
            # Replacement files take priority within a host. The mod precedes the base game.
            files=sorted(base.rglob('*_l_'+folder+'.yml'), key=lambda f:('replace' not in f.relative_to(base).parts,str(f)))
            for path in files:
                try:
                    with path.open(encoding='utf-8-sig',errors='replace') as stream:
                        for line_no,line in enumerate(stream,1):
                            key=line.partition(':')[0].strip()
                            if key in table or (key not in wanted and not (key[3:4]=='_' and key[4:] in wanted)):continue
                            match=KEY.match(line)
                            if match and match[2]:
                                value=match[2]
                                table[key]=dict(text=value,source=src,path=path.relative_to(root).as_posix(),line=line_no,code=line.strip(),file=f'{src} · {path.name} · L{line_no}')
                except OSError:continue
        out[lang]=table
    return out

