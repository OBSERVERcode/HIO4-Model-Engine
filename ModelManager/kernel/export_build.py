"""Keep the author version, successful build sequence and payload digest independent."""
from contextlib import closing
from datetime import datetime, timezone
from hashlib import file_digest, sha256
import json
import os
import re
import sqlite3

from local_mod import plain

FIELDS = ('work_version', 'build_number', 'built_at', 'content_sha256')


def ledger(data, key):
    path = data/'export-history'/key/'builds.sqlite'
    if os.path.lexists(path) and not plain(path):
        raise ValueError('作品构建登记路径无效')
    return path


def previous(data, key, folder):
    """An export uses a private copy. A preview never creates or updates a ledger."""
    number = 0
    if data is not None and plain(path := ledger(data,key)) and path.stat().st_size:
        with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            row = db.execute('SELECT number FROM builds WHERE project=?',(key,)).fetchone()
            if row:
                number = row[0]
    elif data is None and plain(folder/'export_identity.json'):
        # Standalone API calls have no manager data directory.
        marker = json.loads((folder/'export_identity.json').read_text('utf8'))
        if marker.get('project') == key:
            number = marker.get('build_number',0)
    if type(number) is not int or number < 0:
        raise ValueError('作品构建登记无效')
    # An old build is evidence only. Recompute all names from today's project.
    return number,{'models':{}}


def reserve(db,data,key,number,names):
    # The history transaction commits the counter and snapshot together, even
    # when the user has changed the output directory since their last export.
    db.execute('ATTACH DATABASE ? AS builds_db',(str(ledger(data,key)),))
    db.execute('CREATE TABLE IF NOT EXISTS builds_db.builds(project TEXT PRIMARY KEY,number INTEGER,names TEXT)')
    row = db.execute('SELECT number FROM builds_db.builds WHERE project=?',(key,)).fetchone()
    if (row[0] if row else 0) != number-1:
        raise ValueError('同一作品已在另一窗口导出，请重新导出')
    db.execute('INSERT OR REPLACE INTO builds_db.builds VALUES(?,?,?)',
               (key,number,json.dumps(names,sort_keys=True)))


def content_digest(mod):
    """Hash relative names and bytes. Omit the build envelope and author version."""
    digest = sha256()
    for path in sorted((p for p in mod.rglob('*') if p.is_file()),key=lambda p:p.as_posix()):
        rel = path.relative_to(mod).as_posix()
        if rel in ('hoi4/manifest.json','hio4/manifest.json'):
            record = json.loads(path.read_text('utf8'))
            for field in FIELDS:
                record.pop(field,None)
            checksum = sha256(json.dumps(record,sort_keys=True,separators=(',',':')).encode()).digest()
        elif rel == 'descriptor.mod':
            content = re.sub(rb'(?m)^version[ \t]*=.*$',b'',path.read_bytes())
            checksum = sha256(content).digest()
        else:
            with path.open('rb') as f:
                checksum = file_digest(f,'sha256').digest()
        digest.update(rel.encode('utf8')+bytes(1)+checksum)
    return digest.hexdigest()


def stamp(folder,key,result,version,number,names):
    payload = result['payload_name']
    mod = folder/'mod'/payload
    fields = dict(work_version=version,build_number=number,
                  built_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                  content_sha256=content_digest(mod))
    manifest = mod/'hoi4/manifest.json'
    if manifest.is_file():
        doc = json.loads(manifest.read_text('utf8'))
        if doc.get('id') != key:
            raise ValueError('插件作品号与项目登记不一致')
        doc.update(fields)
        manifest.write_text(json.dumps(doc,ensure_ascii=False,indent=2),'utf8')
    marker = dict(project=key,payload=payload,names=names,**fields)
    (folder/'export_identity.json').write_text(json.dumps(marker,indent=2,sort_keys=True),'utf8')
    result.update(fields)
