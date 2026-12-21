"""Project outputs for classification and preview only. Never create has_tech pins."""
from functools import lru_cache
from pathlib import Path
from native_fields import roots,read_nodes
from hio4_source_scan import fields,scalar
from hio4_tier_plan import catalog,host


@lru_cache(maxsize=512)
def equipment_index(path,version):
    entries={}
    for group in fields(read_nodes(path),'equipments'):
        if not isinstance(group,list):continue
        for item in group:
            nodes=item['value']
            if not isinstance(nodes,list):continue
            year=scalar(nodes,'year') or ''
            entries[item['key']]=dict(equipment_file=path.name,year=int(year) if year.isdigit() and len(year)<=4 else 0,
                level=scalar(nodes,'visual_level') or '',parent=scalar(nodes,'parent') or '')
    return entries


def equipment_info(project,keys):
    remaining=set(keys)
    seen=set()
    for _,root in roots(project):
        for path in sorted((root/'common/units/equipment').glob('*.txt')):
            if not remaining:return
            if path.name.casefold() in seen:continue
            seen.add(path.name.casefold())
            try:stat=path.stat()
            except OSError:continue
            entries=equipment_index(path,(stat.st_mtime_ns,stat.st_size))
            for eq in remaining.intersection(entries):
                yield eq,entries[eq]
                remaining.remove(eq)


def project_outputs(project,only=None):
    items={}
    for role,row in catalog(host(project)).items():
        for record in row.get('special',[]):
            eq=record['equipment']
            if only and eq!=only:continue
            item=items.setdefault(eq,dict(role=role,equipment=eq,base=eq,technology=record['project'],
                sprite=row.get('sprite',''),family=row.get('family') or role,level='',year=0,parent='',
                tech_file='',equipment_file='',special=[],projectOnly=True))
            if record not in item['special']:item['special'].append(record)
    if items:
        for eq,meta in equipment_info(project,items):items[eq].update(meta)
    return items


def project_sources(project,tiers):
    from field_tree import block
    direct=[p for t in tiers.values() for p in t.get('special',[]) if not p.get('viaTech')]
    wanted={p['project'] for p in direct}
    files={p['file'] for p in direct}
    out={}
    for source,root in roots(project):
        for name in sorted(files):
            if Path(name).name!=name:continue
            rel='common/special_projects/projects/'+name
            for node in read_nodes(root/rel):
                if node['key'] in wanted and isinstance(node['value'],list):
                    out.setdefault(node['key'],dict(tree=block(source,rel,node,'特殊项目')))
    return out

