"""Register one project export with the local launcher without editing the payload."""
from pathlib import Path
import hashlib
import json
import os
import re
import tempfile

from project_library import plain


def mod_folder():
    # Use the redirected Documents location, including OneDrive users.
    if os.name != 'nt':
        return Path.home()/'Documents/Paradox Interactive/Hearts of Iron IV/mod'
    import ctypes
    buf=ctypes.create_unicode_buffer(32768)
    if ctypes.windll.shell32.SHGetFolderPathW(None,5,None,0,buf) or not buf.value:
        raise ValueError('无法定位 Windows 文档目录')
    return Path(buf.value)/'Paradox Interactive/Hearts of Iron IV/mod'


def identity(project):
    return 'h4_'+hashlib.sha256(project['project_uid'].encode()).hexdigest()[:16]


def save_record(file,record):
    file.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=file.parent,delete=False) as tmp:
        tmp.write(json.dumps(record,ensure_ascii=False).encode())
    try:
        os.replace(tmp.name,file)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def remember(data,project,result):
    if not result.get('preview'):
        folder=(result.get('patch') or {}).get('directory') or result['path']
        path=Path(folder).resolve()
        key=identity(project)
        save_record(data/'local-mods'/(key+'.last.json'),str(path))
        # An already registered export can change dependencies, name or version
        # without changing path. Never install or retarget a launcher entry here.
        try:
            record=read_record(data/'local-mods'/(key+'.json'),{})
            if record.get('path')!=str(path):return
            status=manage(project,path.parent,data,{})
            if status['conflict']:
                result.setdefault('warnings',[]).append('本地 .mod 已被外部修改，保留现有注册文件')
            elif status['registered'] and not status['current'] and status['path']==str(path):
                manage(project,path.parent,data,dict(status,operation='register'))
        except (OSError,ValueError) as error:
            result.setdefault('warnings',[]).append('作品已导出，本地注册更新失败 '+str(error))


def read_record(file,default):
    if not plain(file):return default
    return json.loads(file.read_text('utf-8-sig'))


def payload_name(folder,key):
    """Keep project identity independent of the exported folder name."""
    marker=folder/'export_identity.json'
    if not os.path.lexists(marker):return key
    if not plain(marker):return None
    try:
        data=read_record(marker,{})
    except (ValueError,OSError):
        return None
    if not isinstance(data,dict) or data.get('project')!=key:return None
    name=data.get('payload')
    if isinstance(name,str) and re.fullmatch('[A-Z][A-Z0-9_]{0,47}',name):
        return name
    return None


def output(folder,key):
    """Only accept the exact portable pair produced by mod_export.delivery."""
    name=payload_name(folder,key)
    if not name:return None
    mod=folder/'mod'/name
    external=mod.with_suffix('.mod')
    desc=mod/'descriptor.mod'
    if not all(plain(d,True) for d in (folder,mod.parent,mod)) or not all(plain(f) for f in (desc,external)):
        return None
    text=desc.read_text('utf-8-sig').rstrip()
    if external.read_text('utf-8-sig').strip()!=text+'\npath="mod/'+name+'"':
        return None
    if re.search(r'(?mi)^\s*(?:path|archive|remote_file_id)\s*=',text):return None
    title=re.search(r'(?m)^name="([^"\r\n]+)"$',text)
    if not title:return None
    return dict(path=str(folder),name=title[1],payload=name,text=text+'\npath="'+mod.as_posix()+'"\n')


def export_folders(base,key):
    """Stable output paths plus pre-upgrade exports, newest first."""
    if not base.is_dir():return
    yield base/('Mod_'+key)
    yield base/('USA_'+key)/'UTT_USA_027'
    for d in sorted(base.iterdir(),key=lambda p:p.name[-22:],reverse=True):
        if d.name.startswith(('Mod_','USA_')) and plain(d,True):
            folder=d/'UTT_USA_027' if d.name.startswith('USA_') else d
            if plain(folder,True) and plain(folder/'export_identity.json') and payload_name(folder,key):
                yield folder
        if re.fullmatch(r'(?:Cross_027|Independent_027|Multi_027F|USA|B2f)_\d{8}_\d{6}_\d{6}',d.name) and plain(d,True):
            yield d/'UTT_USA_027' if d.name.startswith('USA_') else d


def latest(base,data,key):
    saved=read_record(data/'local-mods'/(key+'.last.json'),'')
    roots=[Path(saved)] if saved and Path(saved).is_absolute() else []
    # A newer export can reuse an older directory, including a custom destination.
    for folder in [*roots,*export_folders(base,key)]:
        if not plain(folder,True):continue
        try:
            item=output(folder.resolve(),key)
            if item:return item
        except (ValueError,OSError):continue
    return {}


def normalized(text):
    # Launcher may move supported_version past dependencies and re-indent
    # both lists. Preserve list order, duplicates and every field value.
    tokens=re.findall(r'"[^"]*"|[^\s"]+',text.lstrip('\ufeff'))
    if tokens.count('supported_version=')==tokens.count('dependencies={')==1:
        i=tokens.index('supported_version=')
        j=tokens.index('dependencies={')
        if (j<i and i+1<len(tokens) and tokens[i+1].startswith('"')
                and tokens[j+1:i][-1:]==['}']
                and all(v.startswith('"') for v in tokens[j+1:i-1])):
            tokens[j:i+2]=tokens[i:i+2]+tokens[j:i]
    return tokens


def manage(project,base,data,request):
    key=identity(project)
    home=mod_folder()
    receipt=data/'local-mods'/(key+'.json')
    record=read_record(receipt,{})
    latest_mod=latest(base,data,key)
    # Retain an existing launcher's basename across upgrades and export-prefix changes.
    launcher=record.get('launcher',key) if record else latest_mod.get('payload',key)
    if launcher!=key and not re.fullmatch('[A-Z][A-Z0-9_]{0,47}',str(launcher)):
        raise ValueError('本地注册名称无效')
    dest=home/(launcher+'.mod')
    path=latest_mod.get('path','')
    action=request.get('operation','status')
    exists=os.path.lexists(dest)
    previous=dest.read_bytes() if plain(dest) else None
    owned=bool(previous and record.get('descriptor') and
               normalized(previous.decode('utf-8-sig',errors='replace'))==normalized(record['descriptor']))
    conflict=exists and not owned
    current=owned and record.get('path')==path and record['descriptor']==latest_mod.get('text')
    enabled=False
    try:
        load=read_record(home.parent/'dlc_load.json',{})
        enabled=('mod/'+dest.name).lower() in [str(x).replace('\\','/').lower() for x in load['enabled_mods']]
    except (KeyError,TypeError,ValueError,OSError):pass
    if action=='status':
        return dict(key=key,path=path,name=latest_mod.get('name',''),descriptor=str(dest),
                    registered=owned,current=current,conflict=conflict,enabled=enabled,
                    registeredPath=record['path'] if owned else '')
    if request.get('path')!=path or request.get('registeredPath')!=(record['path'] if owned else ''):
        raise ValueError('导出或注册记录已变化，请刷新后重试')
    if action=='open' and path:
        os.startfile(path,'explore')
        return manage(project,base,data,{})
    if conflict:raise ValueError('已有同名或外部修改的 .mod，已保留原文件')
    if action=='uninstall':
        if not owned or not plain(dest) or dest.read_bytes()!=previous:
            raise ValueError('找不到本项目可安全卸载的注册记录')
        dest.unlink()
        receipt.unlink(missing_ok=True)
    elif action=='register' and path:
        if not home.is_dir():raise ValueError('未找到游戏用户目录 '+str(home))
        if (home/launcher).exists():raise ValueError('同名本地 Mod 目录已存在，请先核对，未覆盖')
        if current:return manage(project,base,data,{})
        text=latest_mod['text']
        with tempfile.NamedTemporaryFile(dir=home,delete=False) as tmp:
            tmp.write(text.encode('utf8'))
        try:
            if owned:
                if not plain(dest) or dest.read_bytes()!=previous:raise ValueError('本地描述文件已变化')
                os.replace(tmp.name,dest)
            else:
                # Exclusive creation, even if another instance won the race.
                with dest.open('xb') as f:f.write(text.encode('utf8'))
            try:
                save_record(receipt,dict(path=path,descriptor=text,launcher=launcher))
            except OSError:
                if plain(dest) and dest.read_bytes()==text.encode('utf8'):
                    if previous is None:dest.unlink()
                    else:dest.write_bytes(previous)
                raise
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    else:raise ValueError('未找到本项目可用的导出，或操作无效')
    return manage(project,base,data,{})

