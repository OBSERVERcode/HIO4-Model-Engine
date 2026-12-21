"""Read native sharing keys from the selected game and host. No asset imports."""
from native_fields import roots, read_nodes
import re

def options(state):
    items={'countries':set(),'ideologies':{'democratic','fascism','communism','neutrality'},
           'cultures':set(),'sub_units':set(),'dlcs':set()}
    for _,root in roots(state['project']):
        for folder,field in [('country_tags','countries'),('ideologies','ideologies'),('units','sub_units')]:
            for path in (root/'common'/folder).glob('*.txt'):
                for block in read_nodes(path):
                    if field=='countries':
                        tag=block.get('key') or ''
                        if tag!='GEN' and re.fullmatch('[A-Z][A-Z0-9]{2}',tag):items[field].add(tag)
                    elif block['key']==field and isinstance(block['value'],list):
                        for node in block['value']:
                            name=node.get('key') or ''
                            if isinstance(node['value'],list) and re.fullmatch('[A-Za-z0-9_]+',name):
                                items[field].add(name)
        file=root/'common/graphicalculturetype.txt'
        if file.exists():
            for x in read_nodes(file):
                name=x['key'] or x['value']
                if isinstance(name,str) and not name.endswith('_2d') and re.fullmatch('[A-Za-z0-9_]+',name):
                    items['cultures'].add(name)
        for path in (root/'dlc').glob('*/*.dlc'):
            for node in read_nodes(path):
                if node['key']=='name' and isinstance(node['value'],str):
                    title=node['value'].strip('"')
                    if title and not re.search(r'["\\\r\n]',title):items['dlcs'].add(title)
        # Include trigger names as spelled in the installed scripts.
        for directory in ['common/technologies','gfx/interface/equipmentdesigner/graphic_db']:
            for path in (root/directory).glob('*.txt'):
                for line in path.read_text('utf-8-sig',errors='replace').splitlines():
                    items['dlcs'].update(re.findall(r'\bhas_dlc\s*=\s*"([^"\\\r\n]+)"',line.split('#')[0]))
    from cross_export import parse_header
    return {**{k:sorted(v) for k,v in items.items()},'groups':parse_header(state['project'])}
