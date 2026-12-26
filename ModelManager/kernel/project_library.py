"""List saved local projects and initialise independent working copies from their state."""
import project_layers
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import sqlite3
import re
import shutil
import stat

from hio4_core import COLLECTIONS, SCHEMA_VERSION, new_uid, open_db, load, validate
from hio4_portable import storage_dumps, storage_loads


def plain(path,folder=False):
    try:
        info=path.lstat()
        if getattr(info,'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT:return False
        return (stat.S_ISDIR if folder else stat.S_ISREG)(info.st_mode)
    except OSError:return False


def saved_files(root,excluded):
    for entry in sorted(root.iterdir(),key=lambda p:p.name.casefold()):
        if entry.name.startswith('.') or entry.name in excluded:continue
        if plain(entry,True):
            path=entry/'project.sqlite'
        elif entry.suffix.lower() in ('.db','.sqlite','.sqlite3'):
            path=entry
        else:continue
        if plain(path):yield path


def unsaved(data):
    tabs=data/'project-tabs.json'
    if not plain(tabs):return set()
    try:
        saved=json.loads(tabs.read_text('utf8'))
        return set(saved.get('fresh',[])) | {r['id'] for r in saved['items'] if r.get('kind')=='batch'}
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return set()


def candidates(data,excluded):
    # Loose user files are read-only inputs. Do not descend into their exports,
    # recovery directories or any linked folders.
    for inbox in (data/'project_files',data/'项目文件'):
        if not plain(inbox,True):continue
        for entry in sorted(inbox.iterdir(),key=lambda p:p.name.casefold()):
            if entry.name.startswith('.'):continue
            if plain(entry,True):
                if entry.name.casefold() in ('backups','备份','exports','published'):continue
                for file in sorted(entry.iterdir(),key=lambda p:p.name.casefold()):
                    if not file.name.startswith('.') and file.suffix.lower() in ('.db','.sqlite','.sqlite3') and plain(file):
                        yield file
            elif entry.suffix.lower() in ('.db','.sqlite','.sqlite3') and plain(entry):
                yield entry
    root=data/'projects'
    if not plain(root,True):return
    if plain(data/'project.sqlite'):yield data/'project.sqlite'
    yield from saved_files(root,excluded)
    tests=root/'test'
    if not plain(tests,True):return
    yield from saved_files(tests,set())
    for group in ('Export027','ReleaseTests'):
        base=tests/group
        if all(plain(p,True) for p in (base,base/'data',base/'data/projects')):
            yield from saved_files(base/'data/projects',unsaved(base/'data'))


def default_data(data):
    return Path(os.environ.get('HIO4_TEMPLATE_DATA') or data)


def sources(data,excluded,templates):
    seen=set()
    for path in candidates(data,excluded):
        seen.add(path)
        yield data,path
    other=default_data(data)
    if templates and other!=data and plain(other,True):
        for path in candidates(other,unsaved(other)):
            if path not in seen and not path.is_relative_to(data):yield other,path


def token(data,path):
    parts=[str(data),path.relative_to(data).as_posix()]
    for file in (path,Path(str(path)+'-wal')):
        if file!=path and not file.exists():continue
        if not plain(file):raise ValueError('项目文件不可用')
        info=file.stat()
        parts.extend([info.st_size,info.st_mtime_ns,info.st_ino])
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def read_only(path):
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=0.3)
    db.execute('PRAGMA trusted_schema=OFF')
    db.execute('PRAGMA query_only=ON')
    return db


def summary(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='state'").fetchone():return
    row=db.execute("""SELECT json_extract(payload,'$.project.name'),json_extract(payload,'$.project.project_uid'),
        json_extract(payload,'$.project.revision'),json_extract(payload,'$.project.schema_version'),
        json_extract(payload,'$.project.project_kind'),json_extract(payload,'$.project.model_import.host_kind'),
        json_array_length(payload,'$.models'),json_type(payload,'$.countries'),json_type(payload,'$.routes')
        FROM state WHERE id=1""").fetchone()
    if not row:return
    name,uid,revision,version,kind,host,total,countries,routes=row
    if (not isinstance(name,str) or not name.strip() or not isinstance(uid,str) or not uid
            or not isinstance(revision,int) or version!=SCHEMA_VERSION or kind=='batch'
            or total is None or countries!='array' or routes!='array'):return
    return dict(name=name,host=host or 'vanilla',revision=revision,count=total)


def listing(data,excluded,templates=False):
    rows=[]
    skipped=0
    for base,path in sources(data,excluded,templates):
        try:
            key=token(base,path)
            with closing(read_only(path)) as db:item=summary(db)
            if not item:
                skipped+=1
                continue
            if path.is_relative_to(base/'project_files'):label=path.relative_to(base/'project_files').as_posix()
            elif path.is_relative_to(base/'项目文件'):label=path.relative_to(base).as_posix()
            else:label=path.name if path.parent==base else path.relative_to(base/'projects').as_posix()
            # Only a workspace-local database can correspond to an existing tab.
            local_id=None
            if base==data:
                if path==data/'project.sqlite':local_id='main'
                elif path.parent.parent==data/'projects' and path.name=='project.sqlite':local_id=path.parent.name
            rows.append(dict(item,key=key,file=label,local_id=local_id,
                             document=str(path) if base==data and path.is_relative_to(data/'project_files') else None))
        except (OSError,sqlite3.Error,ValueError):skipped+=1
    rows.sort(key=lambda r:(r['name'].casefold(),-r['revision'],r['file']))
    return dict(items=rows,skipped=skipped,folder=str((default_data(data) if templates else data)/'project_files'))


def resolve_source(data,excluded,key):
    for base,path in sources(data,excluded,True):
        try:current=token(base,path)
        except (OSError,ValueError):continue
        if current==key:return base,path
    raise ValueError('来源项目已变化，请刷新项目列表')


# Read the data records of a standard sqlite3 .dump / iterdump only.
# Neither the supplied schema nor SQL expressions ever run on a connection.
_DUMP_TABLES={'state':2,'changes':5,'builds':4,'preparation':2,'project_layers':5,'layer_manifest':2}
_DUMP_INSERT=re.compile(r"""INSERT\s+INTO\s+(["`]?)(\w+)\1\s+VALUES\s*\(""",re.I)


def dump_row(text,start,count):
    values=[]
    for n in range(count):
        while text[start].isspace():start+=1
        if text[start]=="'":
            start+=1
            end=start
            while True:
                end=text.index("'",end)
                if text[end+1]!="'":break
                end+=2
            value=text[start:end].replace("''","'")
            start=end+1
        else:
            match=re.compile(r'-?\d+|NULL',re.I).match(text,start)
            if not match:raise ValueError
            value=None if match[0].upper()=='NULL' else int(match[0])
            start=match.end()
        values.append(value)
        while text[start].isspace():start+=1
        if text[start]!=(',' if n+1<count else ')'):raise ValueError
        start+=1
    if text[start:].strip()!=';':raise ValueError
    return values


def restore_dump(path,target):
    target.touch(exist_ok=False)
    try:
        with closing(open_db(target)) as db, db, path.open(encoding='utf-8-sig') as stream:
            db.execute('BEGIN')
            project_layers.ensure_tables(db)
            db.execute('CREATE TABLE preparation (id INTEGER PRIMARY KEY, payload TEXT NOT NULL)')
            pending=[]
            for line in stream:
                if not pending and (not line.strip() or line.lstrip().startswith('--')):continue
                pending.append(line)
                if not line.rstrip().endswith(';'):continue
                sql=''.join(pending).strip()
                if not sqlite3.complete_statement(sql):continue
                pending.clear()
                if sql.upper() in ('BEGIN;','BEGIN TRANSACTION;','COMMIT;','END;','PRAGMA FOREIGN_KEYS=OFF;'):continue
                if re.match(r'CREATE\s+TABLE\s+',sql,re.I):continue
                match=_DUMP_INSERT.match(sql)
                if not match or match[2].lower() not in _DUMP_TABLES:raise ValueError
                table=match[2].lower()
                row=dump_row(sql,match.end(),_DUMP_TABLES[table])
                db.execute('INSERT INTO '+table+' VALUES('+','.join('?' for _ in row)+')',row)
            if pending or not (info:=summary(db)):raise ValueError
            load(db)
            return dict(info,detached=True)
    except (IndexError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        raise ValueError('请选择管理器项目的完整 SQLite 文本备份（.sql）') from exc


def stage_document(path,target):
    # Open read-only, including committed WAL pages. Validate only the staged
    # database, never mutate the document while opening it.
    if not plain(path) or not plain(target.parent,True):raise ValueError('项目文件不可用')
    if path.stat().st_size>shutil.disk_usage(target.parent).free:raise ValueError('项目副本可用空间不足')
    if path.suffix.lower()=='.sql':
        with path.open('rb') as stream:
            if stream.read(16)!=b'SQLite format 3\0':
                return restore_dump(path,target)
    with closing(read_only(path)) as source:
        source.execute('BEGIN')
        info=summary(source)
        if not info:raise ValueError('项目数据库校验失败')
        target.touch(exist_ok=False)
        with closing(sqlite3.connect(target)) as dest:
            source.backup(dest)
            dest.execute('PRAGMA journal_mode=DELETE')
            dest.execute('PRAGMA trusted_schema=OFF')
            if dest.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('SQLite 校验失败')
            load(dest)
    return info


def open_snapshot(data,excluded,key,target):
    base,path=resolve_source(data,excluded,key)
    if target.parent.parent!=data/'projects' or not plain(target.parent,True):raise ValueError('项目目录无效')
    # Local SQLite backups stream pages directly. Keep the HTTP upload limit separate.
    if path.stat().st_size>shutil.disk_usage(target.parent).free:raise ValueError('项目副本可用空间不足')
    # Keep the project identity and history, including committed pages in the WAL.
    with closing(read_only(path)) as db:
        db.execute('BEGIN')
        if not summary(db):raise ValueError('项目数据库校验失败')
        target.touch(exist_ok=False)
        with closing(sqlite3.connect(target)) as dest:
            db.backup(dest)
            dest.execute('PRAGMA journal_mode=DELETE')
        if token(base,path)!=key:raise ValueError('来源项目已变化，请刷新项目列表')


def create(data,excluded,key,name,target):
    if not isinstance(name,str) or not 0<len(name.strip())<=100:raise ValueError('请填写项目名称')
    base,path=resolve_source(data,excluded,key)
    with closing(read_only(path)) as db:
        db.execute('BEGIN')
        if not summary(db) or db.execute('PRAGMA quick_check').fetchone()!=('ok',):
            raise ValueError('项目数据库校验失败')
        state=project_layers.read(db,'state',db.execute('SELECT payload FROM state WHERE id=1').fetchone()[0])
        if token(base,path)!=key:raise ValueError('来源项目已变化，请刷新项目列表')
    if not all(isinstance(state.get(k),list) for k in COLLECTIONS):raise ValueError('缺少项目数据')
    # Only committed model data is inherited. Drafts, builds, history and output paths belong to the source.
    project=state['project']
    project.update(project_uid=new_uid(),name=name.strip(),revision=0,
                   output_dir=str(target.parent/'published'),maintenance_output_dir=str(target.parent/'exports'))
    if 'mod_name' in project:project['mod_name']=name.strip()
    # A fork keeps export preferences, but gets its own title and output.
    for key in ('name','folder'):
        project.get('export_settings',{}).pop(key,None)
    if target.parent.parent!=data/'projects' or not plain(target.parent,True):raise ValueError('项目目录无效')
    target.touch(exist_ok=False)
    with closing(open_db(target)) as db:
        with db:project_layers.insert_state(db,storage_dumps(state,ensure_ascii=False))
        check=load(db)
        errors=validate(check)
        if errors:raise ValueError('\n'.join(errors[:3]))
    return dict(name=project['name'])

