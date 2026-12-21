"""Small read-only index of native script declarations for the interface inspector."""
from pathlib import Path
from hio4_portable import game_root, utt_root
from hio4_source_scan import parse, scalar, fields
import re


def roots(project):
    opts=project.get('model_import') or {}
    kind=opts.get('host_kind')
    if kind in ('kr','rt56','tech60'):
        from hio4_portable import workshop_root,valid_workshop
        value=opts.get('host_path') or workshop_root(kind,project.get('game_root'))
        if valid_workshop(kind,value):yield kind.upper(),Path(value)
    if opts.get('host_kind')=='utt':
        value=opts.get('host_path')
        path=Path(utt_root() if not value or value=='@utt' else value)
        if path.is_absolute() and (path/'descriptor.mod').is_file():
            yield 'UTT',path
    value=project.get('game_root')
    path=Path(game_root() if not value or value=='@game' else value)
    if path.is_absolute() and (path/'common').is_dir():
        yield '原版',path


def read_nodes(path):
    try:
        return parse(path.read_text('utf-8-sig',errors='replace'))
    except (OSError,ValueError,RecursionError):
        return []


def host_country_tags(project):
    """Static host countries remain inspectable even without deployment links."""
    tags=set()
    seen=set()
    for _,root in roots(project):
        for path in sorted((root/'common/country_tags').glob('*.txt')):
            name=path.name.casefold()
            if name in seen:continue
            seen.add(name)
            dynamic=False
            for node in read_nodes(path):
                tag=node['key'] or ''
                if tag=='dynamic_tags':
                    dynamic=node['value']=='yes'
                elif not dynamic and tag!='GEN' and re.fullmatch('[A-Z][A-Z0-9]{2}',tag) and isinstance(node['value'],str):
                    tags.add(tag)
    return sorted(tags)


def definitions(project,tiers):
    """Index just the keys used in this catalog. Do not merge duplicate_archetypes into concrete equipment."""
    from field_tree import block as field_block,controls,rules
    techs={t['technology'] for t in tiers.values()}
    techs.update(p['project'] for t in tiers.values() for p in t.get('special',[]) if p.get('viaTech'))
    ids=set(tiers)|{t['base'] for t in tiers.values()}|{t['role'] for t in tiers.values()}|{t['family'] for t in tiers.values()}
    files={
        'common/technologies':{t['tech_file'] for t in tiers.values()},
        'common/units/equipment':{t['equipment_file'] for t in tiers.values()}|{'x_tank_chassis.txt','x_plane_airframes.txt'}
    }
    out={k:{} for k in ('technologies','equipments','duplicate_archetypes','sprites')}
    out['units']={}
    out['controls']=controls(project)
    out['rules']=rules()
    seen=set()
    for source,root in roots(project):
        for path in sorted((root/'common/units').glob('*.txt')):
            for block in read_nodes(path):
                if block['key']!='sub_units' or not isinstance(block['value'],list):continue
                for unit in block['value']:
                    key=unit['key']
                    if not key or key in seen or not isinstance(unit['value'],list):continue
                    seen.add(key)
                    sprite=scalar(unit['value'],'sprite')
                    if not sprite:continue
                    requirements=fields(unit['value'],'need')
                    if not requirements and (project.get('model_import') or {}).get('host_kind','vanilla')=='vanilla':
                        requirements=fields(unit['value'],'need_equipment')
                    for needs in requirements:
                        if not isinstance(needs,list):continue
                        for need in needs:
                            if need['key'] in ids and isinstance(need['value'],str):
                                out['units'].setdefault(need['key'],[]).append(dict(
                                    name=key,sprite=sprite,amount=need['value'],
                                    tree=field_block(source,'common/units/'+path.name,unit,'作战单位'),
                                    file=f"{source} · common/units/{path.name} · L{unit['line']}"))

        for folder,names in files.items():
            for name in sorted(names):
                if not name or Path(name).name!=name:continue
                path=root/folder/name
                if not path.is_file():continue
                for block in read_nodes(path):
                    kind=block['key']
                    if kind not in ('technologies','equipments','duplicate_archetypes') or not isinstance(block['value'],list):continue
                    for item in block['value']:
                        key=item['key']
                        nodes=item['value']
                        if key not in (techs if kind=='technologies' else ids) or not isinstance(nodes,list):continue
                        meta={'file':f"{source} · {folder}/{name} · L{item['line']}"}
                        meta['tree']=field_block(source,folder+'/'+name,item,{'technologies':'科研','equipments':'装备','duplicate_archetypes':'派生定位'}[kind])
                        for prop in ('year','start_year','archetype','parent','derived_variant_name','variant_name','visual_level','picture','is_archetype'):
                            value=scalar(nodes,prop)
                            if value:meta[prop]=value
                        if kind=='technologies':
                            meta['unlocks']=[n['value'] for group in fields(nodes,'enable_equipments') if isinstance(group,list)
                                             for n in group if n['key'] is None and isinstance(n['value'],str)]
                            meta['next']=[scalar(v,'leads_to_tech') for v in fields(nodes,'path') if isinstance(v,list) and scalar(v,'leads_to_tech')]
                        if kind=='duplicate_archetypes':
                            meta['types']=[v['value'] for block in fields(nodes,'type') if isinstance(block,list)
                                           for v in block if isinstance(v['value'],str)]
                            for sub in fields(nodes,'for_each'):
                                if isinstance(sub,list):
                                    meta['rules']=[' '.join(n['code'].split()) for n in sub if n['key'] in ('variant_name','derived_variant_name')]
                        out[kind].setdefault(key,meta)
    from host_art import sprites
    for name,entry in sprites(tuple(roots(project))).items():
        key=re.sub(r'^GFX_(?:[A-Z0-9]{3}_)?','',name).removesuffix('_medium')
        if key in ids or key in techs:out['sprites'][name]=entry
    return out
