"""Read Steam registration/library manifests; never scan drives recursively."""
import os
import re
from pathlib import Path


def valid_game_root(path):
    if not path:return False
    p=Path(path)
    return (p/'gfx').is_dir() and (p/'common').is_dir() and ((p/'hoi4.exe').is_file() or (p/'hoi4').is_file())


def vdf_values(path,key):
    try:text=Path(path).read_text('utf-8-sig',errors='replace')
    except OSError:return []
    values=re.findall(r'"'+re.escape(key)+r'"\s*"((?:\\.|[^"\\])*)"',text,re.I)
    return [v.replace('\\\\','\\').replace('\\"','"') for v in values]


def steam_roots():
    candidates=[]
    try:
        import winreg
        for hive,key in ((winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam'),(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\Valve\Steam'),(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\WOW6432Node\Valve\Steam')):
            try:
                with winreg.OpenKey(hive,key) as handle:
                    for value in ('SteamPath','InstallPath'):
                        try:candidates.append(Path(winreg.QueryValueEx(handle,value)[0]))
                        except OSError:pass
            except OSError:pass
    except ImportError:pass
    for env in ('ProgramFiles(x86)','ProgramFiles'):
        if os.environ.get(env):candidates.append(Path(os.environ[env])/'Steam')
    return list(dict.fromkeys(candidates))


def find_game_root(preferred='',roots=None):
    if valid_game_root(preferred):return str(Path(preferred).resolve())
    if os.environ.get('HIO4_OFFLINE')=='1':return ''
    explicit=os.environ.get('HIO4_GAME_ROOT','')
    if valid_game_root(explicit):return str(Path(explicit).resolve())
    libraries=[]
    for steam in steam_roots() if roots is None else map(Path,roots):
        libraries.append(steam)
        for config in (steam/'steamapps/libraryfolders.vdf',steam/'config/libraryfolders.vdf'):
            libraries.extend(Path(p) for p in vdf_values(config,'path'))
            # Older Steam versions used numbered key/value entries.
            try:text=config.read_text('utf-8-sig',errors='replace')
            except OSError:continue
            libraries.extend(Path(v.replace('\\\\','\\')) for v in re.findall(r'"\d+"\s*"([^"\n]+)"',text))
    for library in dict.fromkeys(libraries):
        common=(library/'steamapps/common').resolve()
        manifest=library/'steamapps/appmanifest_394360.acf'
        names=vdf_values(manifest,'installdir') or ['Hearts of Iron IV']
        for name in names:
            candidate=(common/name).resolve()
            if candidate.is_relative_to(common) and valid_game_root(candidate):return str(candidate)
    return ''


def apply_game_default(state):
    project=state['project'];found=find_game_root(project.get('game_root',''))
    if found:project['game_root']=found
    return state
