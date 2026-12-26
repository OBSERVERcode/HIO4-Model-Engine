"""Standalone output ownership follows the library's real-world hierarchy."""
from collections import defaultdict
import json
import re

from hio4_host_profiles import SHARED, roles_by_id
from hio4_source_scan import scalar

SERIES = json.loads((SHARED/'reality_series.json').read_text('utf8'))


def compact(value, limit=12):
    from hio4_symbols import author_initials
    raw = str(value or '').upper()
    parts = [author_initials(part) for part in re.split(r'[\W_]+',raw)]
    code = '_'.join(filter(None,parts))[:limit].rstrip('_') or 'X'
    if re.fullmatch(r'CON|PRN|AUX|NUL|COM\d|LPT\d',code):
        code='X_'+code
    return code


def positions(state):
    """Match the three selectors in positionCatalog.ts, including saved overrides."""
    project = state['project']
    roles = roles_by_id(project)
    series = {}
    exact = {(r.get('major'), r.get('name')):r.get('code') for r in roles.values()}
    for r in roles.values():
        major, group = r.get('major') or 'CUSTOM', r.get('group') or ''
        series.setdefault((major,group), SERIES.get(group) or
                          exact.get((major,group)) or r.get('code') or group or 'CUSTOM')
    for major in project.get('reality_classification_catalog',()):
        for group in major.get('children',()):
            if group.get('code'):series[major['code'],group['key']]=group['code']
    countries = {c['country_uid']:c.get('source_tag') or 'GEN' for c in state['countries']}
    families = {f['family_uid']:f for f in state['families']}
    result = {}
    for m in state['models']:
        f = families.get(m.get('family_uid'),{})
        tag = compact(countries.get(f.get('country_uid') or m.get('country_uid'),'GEN'),8)
        key = m.get('reality_role',f.get('reality_role'))
        r = roles.get(key)
        if not r:
            result[m['model_uid']] = dict(country=tag,role=key or '',levels=['X','UNCLASSIFIED','UNCLASSIFIED'],
                                          branch='unassigned')
            continue
        major, group = r.get('major') or 'CUSTOM', r.get('group') or ''
        branch = project.get('major_branches',{}).get(major) or r.get('branch') or 'unassigned'
        result[m['model_uid']] = dict(country=tag,role=key,branch=compact(branch).lower(),
            levels=[compact(major,8),compact(series[major,group]),compact(r.get('code') or key)])
    return result


class Layout:
    def __init__(self,state,work,prefix):
        self.domain=prefix
        self.positions=positions(state)
        self.mesh_dirs={}
        self.mesh_owners={}
        self.files=defaultdict(set)
        self.symbols=defaultdict(set)
        self.direct=defaultdict(set)
        self.materials=defaultdict(set)

    def register(self,uid,result,graph):
        for item in result['files']:
            self.files[item['relative'].lower()].add(uid)
        root=next((d for d in result['declarations'] if d['kind']=='entity' and d['name']==result['entity']),None)
        mesh=scalar(root['nodes'],'pdxmesh') if root else None
        for d in result['declarations']:
            self.symbols[d['kind'],d['name']].add(uid)
            if d['kind']=='pdxmesh' and d['name']==mesh and (token:=scalar(d['nodes'],'file')):
                self.direct[graph.file(token,d['relative'])['relative'].lower()].add(uid)

    def group(self,rel):
        key=rel.lower()
        ids=self.files.get(key,set())
        if not ids:return 'shared/X/UNCLASSIFIED/UNCLASSIFIED'
        # An independent model wins over a parent using it as an attachment.
        # Multiple consumers never turn the physical mesh into multiple units.
        candidates=self.direct.get(key) or ids
        primary=min(candidates,key=lambda uid:(self.positions[uid]['levels'][0]=='X',uid))
        pos=self.positions[primary]
        country=pos['country'] if len({self.positions[i]['country'] for i in ids})==1 else 'shared'
        return '/'.join([country,*pos['levels']])

    def declaration(self,kind,name):
        users=[self.positions[uid] for uid in self.symbols.get((kind,name),())]
        def common(key):
            values={p[key] for p in users}
            return next(iter(values)) if len(values)==1 else 'shared'
        country=common('country')
        branch=common('branch')
        ext='.gfx' if kind=='pdxmesh' else '.asset'
        return f'gfx/entities/{self.domain}_{country}_{branch}{ext}'

    def animation_group(self,ids):
        categories={dict(I='infantry',T='tanks',V='vehicles',A='aircraft',H='aircraft',S='ships',M='missiles')
                    .get(self.positions[i]['levels'][0],'shared') for i in ids}
        return next(iter(categories)) if len(categories)==1 else 'shared'

    def describe(self):
        ids={uid for group in self.files.values() for uid in group}
        return dict(domain=self.domain,mesh_dirs=self.mesh_dirs,mesh_owners=self.mesh_owners,
                    models={i:self.positions[i] for i in sorted(ids)},
                    mesh_users={rel:sorted(ids) for rel,ids in sorted(self.files.items()) if rel.endswith('.mesh')})
