"""Portable project paths. Runtime APIs use absolute paths; SQLite stores package/game tokens."""
import json
import os
from functools import lru_cache
from pathlib import Path
PACKAGE_ROOT = Path(__file__).resolve().parents[1]
@lru_cache(maxsize=1)
def game_root():
    from hio4_game_install import find_game_root
    if os.environ.get('HIO4_OFFLINE')=='1':return ''
    return find_game_root(os.environ.get('HIO4_GAME_ROOT',''))

def workshop_host(kind):
    if kind=='kr':return 'Kaiserreich','1521695605'
    from hio4_host_profiles import EXTENDED
    return EXTENDED[kind]['label'],EXTENDED[kind]['workshop']


def valid_kr(root):
    return valid_workshop('kr',root)


def valid_workshop(kind,root):
    name,workshop=workshop_host(kind)
    if not root or str(root).startswith('@'):return False
    from hio4_source_scan import parse,scalar
    p=Path(root)
    try:
        meta=parse((p/'descriptor.mod').read_text('utf-8-sig'))
    except (OSError,ValueError,RecursionError):return False
    return (scalar(meta,'name')==name and scalar(meta,'remote_file_id') in (None,workshop)
            and (p/'common/technologies').is_dir() and (p/'common/units/equipment').is_dir())


def kr_root(game=None):
    return workshop_root('kr',game)


def workshop_root(kind,game=None):
    _,workshop=workshop_host(kind)
    env='HIO4_'+kind.upper()+'_ROOT'
    if os.environ.get('HIO4_OFFLINE')=='1':return ''
    from hio4_game_install import steam_roots,vdf_values
    candidates=[]
    if os.environ.get(env):candidates.append(Path(os.environ[env]))
    if game or game_root():
        candidates.append(Path(game or game_root()).parent.parent/'workshop/content/394360'/workshop)
    for steam in steam_roots():
        for lib in [steam,*map(Path,vdf_values(steam/'steamapps/libraryfolders.vdf','path'))]:
            candidates.append(lib/'steamapps/workshop/content/394360'/workshop)
    return next((str(p.resolve()) for p in candidates if valid_workshop(kind,p)),'')


def valid_utt(root):
    if not root or str(root).startswith('@'):return False
    root=Path(root)
    if not root.is_absolute():return False
    return all((root/name).is_file() for name in ('descriptor.mod','common/units/equipment/x_tank_chassis.txt','common/units/equipment/x_plane_airframes.txt')) and (root/'gfx/entities').is_dir()

@lru_cache(maxsize=1)
def utt_root():
    if os.environ.get('HIO4_OFFLINE')=='1':return ''
    from hio4_game_install import steam_roots,vdf_values
    candidates=[]
    if os.environ.get('HIO4_UTT_ROOT'):candidates.append(Path(os.environ['HIO4_UTT_ROOT']))
    libraries=[]
    if game_root():libraries.append(Path(game_root()).parent.parent.parent)
    for steam in steam_roots():
        libraries.append(steam)
        libraries.extend(Path(x) for x in vdf_values(steam/'steamapps/libraryfolders.vdf','path'))
    for library in dict.fromkeys(libraries):
        candidates.append(library/'steamapps/workshop/content/394360/3413890094')
    return next((str(p.resolve()) for p in candidates if valid_utt(p)),'')

def require_utt_assets(state):
    p=state['project']
    if p.get('utt_assignment_version')==2 and not valid_utt(next((x['root_path'] for x in state['sources'] if '3413890094' in x.get('name','')),None)):
        raise ValueError('请选择 UTT 3.0 的 Steam 目录 3413890094')

def bind_catalog(state, *, check=False):
    """Keep local asset references tied to the selected UTT directory."""
    p=state['project']
    options=p.get('model_import') or {}
    kind=options.get('host_kind')
    if check and kind in ('kr','rt56','tech60'):
        value=options.get('host_path') or workshop_root(kind,p.get('game_root'))
        if value and not valid_workshop(kind,value):raise ValueError('请选择正确的宿主目录 '+' '.join(workshop_host(kind)))
        options['host_path']=str(Path(value).resolve()) if value else ''
    if p.get('utt_assignment_version')!=2:return state
    opts=p['model_import']
    if p.get('utt_name_format')!=2:
        opts.setdefault('name_format','[{year}] {name}')
        p['utt_name_format']=2
        if not p.get('mod_name'):p['mod_name']='UTT | Named Models - 18 Nations'
    source=next((x for x in state['sources'] if '3413890094' in x.get('name','')),None)
    if not source:return state
    active=opts.get('host_kind')=='utt'
    root=(opts.get('host_path') if active else source.get('root_path')) or '@utt'
    if root=='@utt':root=utt_root() or '@utt'
    if not valid_utt(root):
        if check and root!='@utt':raise ValueError('请选择 UTT 3.0 的 Steam 目录 3413890094')
        root='@utt'
    else:root=str(Path(root).resolve())
    if active:opts['host_path']=root
    source['root_path']=root
    for m in state.get('models',[]):
        recipe=m.get('source_recipe')
        if recipe and m.get('source_uid')==source['source_uid']:
            recipe['source_path']=root
            recipe['dependency_roots']=[p['game_root']] if p.get('game_root') else []
        if recipe and not recipe.get('scene') and m.get('source_uid')!=source['source_uid'] and m.get('registration_record',{}).get('类别') in ('海军国家池','海军通用池'):
            recipe['source_path']=p.get('game_root') or '@game'
    game_sources={s['source_uid'] for s in state['sources'] if s.get('name')=='HOI4 · 舰船国家池引用'}
    for s in state['sources']:
        if s['source_uid'] in game_sources:s['root_path']=p.get('game_root') or '@game'
    for r in state.get('resources',[]):
        if r.get('source_uid') in game_sources and r.get('usage')=='icon':
            rel=Path(r['relative_path'])
            if rel.is_absolute() or rel.drive or '..' in rel.parts:raise ValueError('无效的原版资源路径')
            r['original_path']=str(Path(p['game_root'])/rel) if p.get('game_root') else '@game/'+rel.as_posix()
        if r.get('source_uid')!=source['source_uid']:continue
        rel=Path(r['relative_path'])
        if rel.is_absolute() or rel.drive or '..' in rel.parts:raise ValueError('无效的 UTT 资源路径')
        r['original_path']=str(Path(root)/rel) if root!='@utt' else '@utt/'+rel.as_posix()
    return state

def transform(value, encode=False):
    if isinstance(value,dict):return {k:transform(v,encode) for k,v in value.items()}
    if isinstance(value,list):return [transform(v,encode) for v in value]
    if not isinstance(value,str):return value
    if not encode:
        if value=='@utt' or value.startswith('@utt/'):
            root=utt_root()
            if not root:return value
            path=(Path(root)/value[5:]).resolve()
            if not path.is_relative_to(Path(root)):raise ValueError('Invalid UTT relative path')
            return str(path)
        if value.startswith('@package/'): 
            p=(PACKAGE_ROOT/value[9:]).resolve()
            if not p.is_relative_to(PACKAGE_ROOT):raise ValueError('Package path escapes package root')
            return str(p)
        if value=='@game':return game_root()
        if value.startswith('@game/'):
            base=game_root()
            if not base:return value
            p=(Path(base)/value[6:]).resolve()
            if not p.is_relative_to(Path(base)):raise ValueError('Game path escapes game root')
            return str(p)
        return value
    p=Path(value)
    if not p.is_absolute():return value
    try:
        rel=p.relative_to(PACKAGE_ROOT)
        return '@package/'+rel.as_posix()
    except ValueError:pass
    if utt_root() and p.is_relative_to(utt_root()):
        rel=p.relative_to(utt_root())
        return '@utt' if str(rel)=='.' else '@utt/'+rel.as_posix()
    game=game_root()
    if game:
        try:
            rel=p.relative_to(Path(game))
            return '@game' if str(rel)=='.' else '@game/'+rel.as_posix()
        except ValueError:pass
    return value

def storage_dumps(value,**kwargs):return json.dumps(transform(value,True),**kwargs)
def storage_loads(value,**kwargs):return transform(json.loads(value,**kwargs))
