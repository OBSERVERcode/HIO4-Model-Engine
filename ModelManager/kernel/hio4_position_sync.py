"""Track placement revisions without touching stable mapping or numbering identities."""
import json
from pathlib import Path

def stamp_position_changes(before, after):
    revision=before['project']['revision']+1
    old_routes={r['route_uid']:r for r in before['routes']}
    for route in after['routes']:
        old=old_routes.get(route['route_uid'])
        if old and any(old.get(k)!=route.get(k) for k in ('major_class','subrange','branch')):
            route['classification_revision']=revision
    base=json.loads((Path(__file__).resolve().parents[1]/'shared/reality_catalog.json').read_text('utf8'))
    roles={r['id']:r for r in base+after['project'].get('reality_catalog',[])}
    old_overrides=before['project'].get('reality_position_overrides',{})
    for identity,override in after['project'].get('reality_position_overrides',{}).items():
        old={**roles.get(identity,{}),**old_overrides.get(identity,{})}
        if any(old.get(k)!=override.get(k,old.get(k)) for k in ('major','subrange','group','branch')):
            override['classification_revision']=revision
