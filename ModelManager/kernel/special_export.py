"""Verified, equipment-only grants for already assigned models. Never create a technology pin."""
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from hio4_source_scan import fields,walk
from hio4_tier_plan import catalog,host
from native_fields import roots,read_nodes


@lru_cache(maxsize=256)
def _definitions(path,stamp):
    definitions=defaultdict(list)
    for group in fields(read_nodes(path),'equipments'):
        if not isinstance(group,list):continue
        for item in group:
            body=item['value']
            if not isinstance(body,list):continue
            year=fields(body,'year')
            definitions[item['key']].append((fields(body,'archetype'),year,item['line']))
    return definitions


@lru_cache(maxsize=32)
def _projects(path,stamp):
    return read_nodes(path)


def _version(path):
    info=path.stat()
    return info.st_mtime_ns,info.st_size


def _grant(root,record):
    # The installed file must still give exactly this equipment at the top level.
    # DLC ownership is a prerequisite, never a claim that the pack is active.
    name=record['file']
    if Path(name).name!=name:return
    path=root/'common/special_projects/projects'/name
    matches=fields(_projects(path,_version(path)),record['project'])
    if len(matches)!=1 or not isinstance(matches[0],list):return
    body=matches[0]
    dlc=[]
    for condition in fields(body,'allowed')+fields(body,'available'):
        if not isinstance(condition,list):return
        for node in condition:
            if node['key']!='has_dlc' or node['op']!='=' or not isinstance(node['value'],str):return
            dlc.append(node['value'])
    output=fields(body,'project_output')
    if len(output)!=1 or not isinstance(output[0],list):return
    grants=[n for n in walk(output[0]) if n['key']=='enable_equipments']
    if len(grants)!=1 or grants[0] not in output[0] or grants[0]['op']!='=':return
    atoms=grants[0]['value']
    if not isinstance(atoms,list) or len(atoms)!=1 or atoms[0]['key'] or atoms[0]['value']!=record['equipment']:return
    return dict(project=record['project'],file=name,line=atoms[0]['line'],dlc=dlc)


def direct_slots(project,wanted):
    if host(project)!='vanilla' or not wanted:return {}
    sources=list(roots(project))
    if len(sources)!=1:return {}
    root=sources[0][1]
    verified={}
    table=catalog('vanilla')
    for role in wanted:
        row=table.get(role,{})
        records=row.get('special',[])
        if row.get('tiers') or len(records)!=1 or 'railway' in role or role.startswith('train_'):continue
        record=records[0]
        if record.get('viaTech'):continue
        try:grant=_grant(root,record)
        except OSError:continue
        if grant:verified[role]=(record['equipment'],grant)
    if not verified:return {}
    matches=defaultdict(list)
    try:
        for path in (root/'common/units/equipment').glob('*.txt'):
            definitions=_definitions(path,_version(path))
            for eq,_ in verified.values():
                for entry in definitions.get(eq,()):matches[eq].append((path.name,*entry))
    except OSError:return {}
    result={}
    for role,(eq,grant) in verified.items():
        if len(matches[eq])!=1:continue
        file,archetypes,years,line=matches[eq][0]
        if archetypes!=[role] or len(years)!=1 or not isinstance(years[0],str) or not years[0].isascii() or not years[0].isdigit() or len(years[0])!=4:continue
        result[role]=dict(equipment=eq,year=int(years[0]),technology='',mode='project',
                          project_unlock=dict(grant,equipment_file=file,equipment_line=line))
    return result


def include_grants(state,plan):
    """Add only direct project targets absent from the ordinary plan. Keep saved state unchanged."""
    if host(state['project'])!='vanilla':return plan
    roles={r['route_uid']:r.get('archetype') for r in state['routes']}
    models={m['model_uid']:m for m in state['models'] if m.get('enabled') and not m.get('deleted')}
    missing=set()
    for d in state['deployments']:
        uid,tag=d['model_uid'],d['game_tag']
        if d.get('deleted') or not d.get('enabled',True) or uid not in models:continue
        m=models[uid]
        for rid in (m.get('route_uid'),*m.get('route_uids',[])):
            role=roles.get(rid)
            if role and (uid,tag,role) not in plan:
                if any(x.get('tech_choices',{}).get('vanilla',{}).get(role) for x in (m,d)):continue
                missing.add((uid,tag,role))
    slots=direct_slots(state['project'],{key[2] for key in missing})
    return {**plan,**{key:slots[key[2]] for key in sorted(missing) if key[2] in slots}}

