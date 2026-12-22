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
        save_record(data/'local-mods'/(identity(project)+'.last.json'),str(Path(folder).resolve()))


def read_record(file,default):
    if not plain(file):return default
    return json.loads(file.read_text('utf-8-sig'))


def output(folder,key):
    """Only accept the exact portable pair produced by mod_export.delivery."""
    mod=folder/'mod'/key
    external=mod.with_suffix('.mod')
    desc=mod/'descriptor.mod'
    if not all(plain(d,True) for d in (folder,mod.parent,mod)) or not all(plain(f) for f in (desc,external)):
        return None
    text=desc.read_text('utf-8-sig').rstrip()
    if external.read_text('utf-8-sig').strip()!=text+'\npath="mod/'+key+'"':
        return None
    if re.search(r'(?mi)^\s*(?:path|archive|remote_file_id)\s*=',text):return None
    title=re.search(r'(?m)^name="([^"\r\n]+)"$',text)
    if not title:return None
    return dict(path=str(folder),name=title[1],text=text+'\npath="'+mod.as_posix()+'"\n')


def latest(base,data,key):
    roots=[]
    saved=read_record(data/'local-mods'/(key+'.last.json'),'')
    if saved and Path(saved).is_absolute():roots.append(Path(saved))
    if base.is_dir():
        for d in base.iterdir():
            if not re.fullmatch(r'(?:Cross_027|Independent_027|USA|B2f)_\d{8}_\d{6}_\d{6}',d.name) or not plain(d,True):continue
            roots.append(d/'UTT_USA_027' if d.name.startswith('USA_') else d)
    for folder in sorted(set(roots),key=lambda p:(p.parent.name if p.name=='UTT_USA_027' else p.name)[-22:],reverse=True):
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
    dest=home/(key+'.mod')
    receipt=data/'local-mods'/(key+'.json')
    record=read_record(receipt,{})
    latest_mod=latest(base,data,key)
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
        if (home/key).exists():raise ValueError('同名本地 Mod 目录已存在，请先核对，未覆盖')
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
                save_record(receipt,dict(path=path,descriptor=text))
            except OSError:
                if plain(dest) and dest.read_bytes()==text.encode('utf8'):
                    if previous is None:dest.unlink()
                    else:dest.write_bytes(previous)
                raise
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    else:raise ValueError('未找到本项目可用的导出，或操作无效')
    return manage(project,base,data,{})

