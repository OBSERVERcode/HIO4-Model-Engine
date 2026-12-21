"""List saved local projects and initialise independent working copies from their state."""
import project_layers
from contextlib import closing
from pathlib import Path
import hashlib
import json
import os
import sqlite3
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
    root=data/'projects'
    if not plain(root,True):raise ValueError('项目文件夹不可用')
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
    if templates and other!=data and plain(other/'projects',True):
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
            label=path.name if path.parent==base else path.relative_to(base/'projects').as_posix()
            # Only a workspace-local database can correspond to an existing tab.
            local_id=None
            if base==data:
                if path==data/'project.sqlite':local_id='main'
                elif path.parent.parent==data/'projects' and path.name=='project.sqlite':local_id=path.parent.name
            rows.append(dict(item,key=key,file=label,local_id=local_id))
        except (OSError,sqlite3.Error,ValueError):skipped+=1
    rows.sort(key=lambda r:(r['name'].casefold(),-r['revision'],r['file']))
    return dict(items=rows,skipped=skipped,folder=str((default_data(data) if templates else data)/'projects'))


def resolve_source(data,excluded,key):
    for base,path in sources(data,excluded,True):
        try:current=token(base,path)
        except (OSError,ValueError):continue
        if current==key:return base,path
    raise ValueError('来源项目已变化，请刷新项目列表')


def open_snapshot(data,excluded,key,target):
    base,path=resolve_source(data,excluded,key)
    if target.parent.parent!=data/'projects' or not plain(target.parent,True):raise ValueError('项目目录无效')
    if path.stat().st_size>1024**3:raise ValueError('项目文件超过 1 GiB')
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

