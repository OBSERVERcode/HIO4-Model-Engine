"""Read managed snapshots without opening a damaged working file for writing."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

BACKUP = re.compile(r'before-\d+-[a-f0-9-]{36}\.sqlite')


def project_info(path):
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        if db.execute('PRAGMA quick_check').fetchone()!=('ok',):
            raise ValueError('SQLite 校验失败')
        row=db.execute('SELECT payload FROM state WHERE id=1').fetchone()
        if not row:raise ValueError('缺少项目数据')
        project=json.loads(row[0])['project']
        uid,revision=project['project_uid'],project['revision']
        if not isinstance(uid,str) or not uid or type(revision)!=int:
            raise ValueError('项目标识或修订无效')
        return dict(uid=uid,revision=revision,name=project['name'])


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def snapshots(root, source, target=None, token=None):
    root=root.resolve()
    key='main' if source==root/'project.sqlite' else source.parent.name
    if key!='main' and source!=root/'projects'/key/'project.sqlite':
        raise ValueError('工作库路径无效')
    folder=root/'backups'/key
    if folder.resolve()!=folder:raise ValueError('备份目录无效')
    try:identity=project_info(source)['uid']
    except (sqlite3.Error,OSError,ValueError,KeyError,TypeError):identity=None
    rows=[]
    files=sorted((p for p in folder.glob('before-*.sqlite') if BACKUP.fullmatch(p.name)),reverse=True)
    auto=folder/'autosave.sqlite'
    for p in ([auto] if auto.exists() else [])+files[:3]:
        row=dict(autosave=True) if p==auto else {}
        row['time']=0 if p==auto else int(p.name.split('-')[1])//1000000
        try:
            if p.is_symlink() or not p.is_file() or p.resolve().parent!=folder:
                raise ValueError('备份文件路径异常')
            if p==auto:row['time']=p.stat().st_mtime_ns//1000000
            info=project_info(p)
            if identity and info['uid']!=identity:raise ValueError('备份与当前项目身份不符')
            fingerprint=digest(p)
            row.update(info,token=p.name+'_'+fingerprint)
        except (sqlite3.Error,OSError,ValueError,KeyError,TypeError) as exc:
            row.update(error=str(exc))
        rows.append(row)
        if target and token and row.get('token')==token:
            # Only closed, single-file DELETE-journal backups are generated here.
            import shutil
            with p.open('rb') as src,target.open('xb') as dest:
                shutil.copyfileobj(src,dest)
            if digest(target)!=fingerprint or project_info(target)!=info:
                raise ValueError('恢复时备份已变化，请重新选择')
            return
    if target:raise ValueError('备份已更新、失效或损坏，请重新选择')
    return dict(rows=rows,verified=bool(identity))
