"""Resolve USA B display resources without editing host equipment, modules or historical designs."""
from pathlib import Path
import re,json
from decimal import Decimal


def native_production_title(family, equipment=''):
    """The unlocked platform is still an unnamed host design."""
    return any(token in value for value in (family,equipment)
               for token in ('chassis','airframe','ship_hull'))


def protect_base_keys(labels, bases):
    """Full names can be the native fallback for an unlocked production row."""
    return {key:text for key,text in labels.items() if key not in bases and
            not (re.match(r'^[A-Z0-9]{3}_',key) and key[4:] in bases)}


def textures(roots, gfx, tech, tag='USA'):
    if not tech:return ''
    prefixes = (tag+'_','') if tag and tag!='*' else ('',)
    for stem in (prefix+tech+suffix for suffix in ('_medium','') for prefix in prefixes):
        path=gfx.get('gfx_'+stem.lower())
        if path and valid_texture(roots,path):return path
    return ''


def valid_texture(roots,path):
    if not re.fullmatch(r'gfx/[A-Za-z0-9_./-]{1,232}\.dds',path) or '..' in path:return False
    for root in roots:
        f=(root/path).resolve()
        if f.is_relative_to(root.resolve()) and f.is_file():
            with f.open('rb') as data:return data.read(4)==b'DDS '
    return False


def compile_stages(groups,orig,source,roster,gfx,roots):
    stages=[]
    sprites={}
    details={}
    # Use the current tier's unlock even when candidate cards come from an earlier tier.
    index={}
    for file in ('vanilla_positions','utt_positions'):
        path=Path(__file__).resolve().parents[1]/'shared'/(file+'.json')
        if path.is_file():
            for r in json.loads(path.read_text('utf8')).values():
                for t in r.get('tiers',[]):
                    if t.get('equipment') and t.get('technology'):index[t['equipment']]=t['technology']
    for k,rows in groups.items():
        if roster[k]['派生自'] and roster[k]['派生自']!=k:continue
        unlock=roster[k]['解锁'].strip()
        tech=index.get(k) or (unlock if re.fullmatch(r'\w+',unlock) else '')
        g=orig.get(k,{})
        research=g.get('科技',{})
        production=g.get('生产',{})
        choices=orig[source(k)]['模型']
        ids=[c['ID'] for c in choices]
        def model(v):
            if v=='原版':return -1
            return 0 if v=='最高权重' else ids.index(v)
        def texture(v):
            if v=='最高权重':
                i=max(range(len(rows)),key=lambda i:Decimal(rows[i][6]))
                return rows[i][2]
            if v in ids:return rows[ids.index(v)][2]
            path=gfx.get(v.lower(),'') if v.startswith('GFX_') else v
            if not valid_texture(roots,path):raise ValueError(f'{k} 缺少阶段图标或格式不支持 {v}')
            return path
        default=textures(roots,gfx,tech) if tech else ''
        equipment_fallback=not default
        if not default:default=textures(roots,gfx,k)
        rv=research.get('图标','原版')
        rt=default if rv=='原版' else texture(rv)
        if rv!='原版':
            if not re.fullmatch(r'[a-zA-Z0-9_]+',tech):raise ValueError(k+' 无唯一解锁科技，无法替换科研图标')
            key='GFX_USA_'+tech+'_medium'
            if sprites.setdefault(key,rt)!=rt:raise ValueError(tech+' 的多个装备指定了不同科研图标')
        follow=production.get('跟随科研',[])
        pv=production.get('图标','跟随科研')
        pt=rt if pv=='跟随科研' or '图标' in follow else '' if pv=='原版' else texture(pv)
        rm=model(research.get('模型','原版'))
        pm=rm if '模型' in follow or '模型' not in production else model(production['模型'])
        # Explicit designer settings win. The production card has no 3D viewport.
        design=g.get('设计器',{}).get('模型',{})
        initial=pm
        if design:
            selection=next(iter(design.values())) if isinstance(design,dict) else design
            initial=model(selection)
        platform = production.get('类型')=='空底盘' or native_production_title(roster[k]['族'],k)
        title=int(not platform and production.get('名称','原版')!='原版')
        stages.append('\t'.join(map(str,[k,rm,pm,initial,title,pt or '-'])))
        def entity(i):return 'H4M_'+rows[i][0]+'_entity' if i>=0 else '原版'
        details[k]={'科技':tech,'科研图标':rt or '宿主','生产图标':pt or '宿主','科研模型':entity(rm),'生产模型':entity(pm),
                    '进入设计器':entity(initial),'科研图标来源':'指定' if rv!='原版' else '装备回退' if equipment_fallback else '科技','宿主预设':'保留','候选来源':source(k),'类型':'空底盘' if platform else '普通装备'}
    gfx_text=['spriteTypes = {']
    for name,path in sorted(sprites.items()):
        gfx_text.append(f'    spriteType = {{ name = "{name}" texturefile = "{path}" }}')
    return stages,details,'\n'.join(gfx_text+['}']) if sprites else ''

def inherited_source(k,orig,roster):
 def family(k):return re.sub(r'_\d+$','',k)
 def order(k):return (int(roster[k]['年份'] or 0),int(k.split('_')[-1]) if k.split('_')[-1].isdigit() else -1)
 if k in orig:return k
 return max((x for x in orig if family(k)==family(x) and roster[k]['族']==roster[x]['族'] and 0<order(x)[0] and order(x)<order(k)),key=order,default=None)
