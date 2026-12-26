"""Local export snapshots. Files are split into immutable, shared 1 MiB blocks."""
import json
import os
import re
import sqlite3
from contextlib import closing,contextmanager
from datetime import datetime
from hashlib import sha256
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory

from local_mod import output,plain,remember

KEEP=3
CHUNK=1024*1024
APP=0x48453431


def database(data,key,root):
    token=sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()
    return data/'export-history'/key/(token+'.sqlite')


@contextmanager
def transaction(data,key,root):
    path=database(data,key,root)
    if path.resolve().is_relative_to(root.resolve()):
        raise ValueError('历史库不能放在导出的作品目录内')
    path.parent.mkdir(parents=True,exist_ok=True)
    if os.path.lexists(path) and not plain(path):
        raise ValueError('导出历史库路径无效')
    with closing(sqlite3.connect(path,timeout=8,isolation_level=None)) as db:
        db.execute('PRAGMA foreign_keys=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        if db.execute('PRAGMA application_id').fetchone()[0]==0:
            db.execute('PRAGMA auto_vacuum=FULL')
        db.execute('BEGIN IMMEDIATE')
        if db.execute('PRAGMA application_id').fetchone()[0]==0 and not db.execute(
                'SELECT 1 FROM sqlite_master LIMIT 1').fetchone():
            db.execute(f'PRAGMA application_id={APP}')
            db.execute('CREATE TABLE blocks(d TEXT PRIMARY KEY, payload BLOB NOT NULL)')
            db.execute('''CREATE TABLE snapshots(id INTEGER PRIMARY KEY AUTOINCREMENT,
                created TEXT,name TEXT,version TEXT,size INTEGER,locked INTEGER DEFAULT 0,
                restored INTEGER,manifest TEXT,checksum TEXT)''')
            db.execute('''CREATE TABLE refs(id INTEGER REFERENCES snapshots ON DELETE CASCADE,
                d TEXT REFERENCES blocks,PRIMARY KEY(id,d)) WITHOUT ROWID''')
            # A failed first backup must leave a usable, empty history.
            db.commit()
            db.execute('BEGIN IMMEDIATE')
        if db.execute('PRAGMA application_id').fetchone()[0]!=APP:
            raise ValueError('无法识别导出历史库，已保留原文件')
        yield db  # Caller commits only after the filesystem operation succeeds.


def current(db):
    return db.execute('SELECT coalesce(max(id),0) FROM snapshots').fetchone()[0]


def scan(root):
    for file in sorted(root.iterdir()):
        if plain(file,True):
            yield file,True
            yield from scan(file)
        elif plain(file):
            yield file,False
        else:
            raise ValueError('导出目录内有链接或特殊文件，已停止覆盖 '+str(file))


def capture(db,root,key,nested,*,legacy=False,restored=None):
    folder=root/'UTT_USA_027' if nested else root
    info=output(folder,key)
    if not info:raise ValueError('本地作品描述不完整，无法保存历史')
    version=re.search(r'(?m)^version="([^"\r\n]*)"',info['text'])
    stamp=datetime.fromtimestamp(root.stat().st_mtime) if legacy else datetime.now()
    files={}
    refs=set()
    size=0
    for file,isdir in scan(root):
        rel=file.relative_to(root).as_posix()
        if isdir:
            files[rel]=None
            continue
        parts=files[rel]=[]
        with file.open('rb') as stream:
            before=os.fstat(stream.fileno())
            while block:=stream.read(CHUNK):
                digest=sha256(block).hexdigest()
                size+=len(block)
                parts.append(digest)
                if digest in refs:continue
                refs.add(digest)
                old=db.execute('SELECT payload FROM blocks WHERE d=?',(digest,)).fetchone()
                if old is None:
                    db.execute('INSERT INTO blocks VALUES(?,?)',(digest,block))
                elif old[0]!=block:
                    raise ValueError('导出历史数据块校验失败，原版已保留')
            after=os.fstat(stream.fileno())
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                raise ValueError('备份时文件发生变化，请重试 '+rel)
    text=json.dumps(files,ensure_ascii=False,separators=(',',':'))
    row=db.execute('''INSERT INTO snapshots(created,name,version,size,restored,manifest,checksum)
        VALUES(?,?,?,?,?,?,?)''',(stamp.isoformat(timespec='seconds'),info['name'],
        version[1] if version else '',size,restored,text,sha256(text.encode()).hexdigest()))
    db.executemany('INSERT INTO refs VALUES(?,?)',((row.lastrowid,d) for d in refs))
    return row.lastrowid


def prune(db):
    # The live revision never consumes one of the three history slots.
    db.execute('''DELETE FROM snapshots WHERE id IN (SELECT id FROM snapshots
        WHERE locked=0 AND id<>(SELECT max(id) FROM snapshots) ORDER BY id DESC LIMIT -1 OFFSET ?)''',(KEEP,))
    db.execute('DELETE FROM blocks WHERE d NOT IN (SELECT d FROM refs)')


def materialize(db,number,target):
    row=db.execute('SELECT manifest,checksum FROM snapshots WHERE id=?',(number,)).fetchone()
    if not row or sha256(row[0].encode()).hexdigest()!=row[1]:
        raise ValueError('版本不存在或清单校验失败')
    target.mkdir()
    for rel,parts in json.loads(row[0]).items():
        path=PureWindowsPath(rel)
        if (not path.parts or path.anchor or '..' in path.parts or path.as_posix()!=rel
                or ':' in rel or any(p.rstrip(' .')!=p for p in path.parts)
                or getattr(os.path,'isreserved',lambda p:False)(rel)):
            raise ValueError('历史版本包含无效路径 '+rel)
        file=target.joinpath(*path.parts)
        if parts is None:
            file.mkdir()
            continue
        with file.open('xb') as out:
            for digest in parts:
                row=db.execute('SELECT payload FROM blocks WHERE d=?',(digest,)).fetchone()
                if not row or sha256(row[0]).hexdigest()!=digest:
                    raise ValueError('备份校验失败，未替换当前导出 '+rel)
                out.write(row[0])


def location(status):
    folder=Path(status['path'])
    nested=folder.name=='UTT_USA_027'
    return (folder.parent if nested else folder),nested


def summary(data,status):
    root,nested=location(status)
    key=status['key']
    path=database(data,key,root)
    rows=[]
    stored=0
    if plain(path) and path.stat().st_size:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            if db.execute('PRAGMA application_id').fetchone()[0]!=APP:
                raise ValueError('导出历史库无效')
            db.row_factory=sqlite3.Row
            rows=[dict(r) for r in db.execute('''SELECT id,created,name,version,size,locked,restored
                FROM snapshots ORDER BY id DESC''')]
            stored=db.execute('SELECT coalesce(sum(length(payload)),0) FROM blocks').fetchone()[0]
    if not rows:
        rows=[dict(id=0,created=datetime.fromtimestamp(root.stat().st_mtime).isoformat(timespec='seconds'),
                   name=status['name'],version='',locked=0,size=None)]
    return dict(rows=rows,stored=stored,keep=KEEP)


def update(state,data,status,q):
    """Resolve all paths from the managed export. The UI supplies revision numbers only."""
    from mod_export import _destination,_publish
    from independent_assets import protect
    key=status['key']
    root,nested=location(status)
    if (not status['path'] or status['path']!=q.get('path') or key!=q.get('key')
            or _destination(root.parent,key,nested)!=root or not plain(root,True)):
        raise ValueError('导出位置已变化，请刷新后重试')
    number=q.get('number')
    action=q['operation']
    if type(number)!=int or number<0:
        raise ValueError('无效的导出版本')
    protect(state,root,replacing=True)
    with transaction(data,key,root) as db:
        head=current(db)
        if q.get('head')!=head:raise ValueError('当前版本已变化，请刷新后重试')
        if action in ('lock','unlock'):
            if head==number==0 and action=='lock':
                number=capture(db,root,key,nested,legacy=True)
            row=db.execute('UPDATE snapshots SET locked=? WHERE id=? AND locked=?',
                           (action=='lock',number,action=='unlock'))
            if row.rowcount!=1:raise ValueError('版本状态已变化，请刷新后重试')
            prune(db)
            db.commit()
            return []
        if action!='restore' or not 0<number<head:
            raise ValueError('请选择一个历史版本')
        with TemporaryDirectory(dir=root.parent,prefix='.mod-restore-') as tmp:
            scratch=Path(tmp)
            fresh=scratch/'restored'
            materialize(db,number,fresh)
            result=dict(path=str(fresh))
            if nested:result['patch']=dict(directory=str(fresh/'UTT_USA_027'))
            _publish(state,root.parent,scratch,key,result,archive=db,restored=number,expected=root)
    try:remember(data,state['project'],result)
    except OSError as e:result.setdefault('warnings',[]).append('回退完成，更新导出记录失败 '+str(e))
    return result.get('warnings',[])

