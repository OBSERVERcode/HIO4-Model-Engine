"""Disposable declaration index shared by preparation scans."""
from contextlib import contextmanager
import json
import sqlite3
import zlib


@contextmanager
def source_index_cache(path):
    if path is None:
        yield None
        return
    db = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=0.2)
        db.execute('''
            CREATE TABLE IF NOT EXISTS declarations (
                path TEXT PRIMARY KEY,
                mtime INTEGER NOT NULL,
                ctime INTEGER NOT NULL,
                size INTEGER NOT NULL,
                payload BLOB NOT NULL
            )
        ''')
    except (OSError, sqlite3.Error):
        if db is not None:
            db.close()
        yield None
        return
    try:
        yield DeclarationIndex(db)
    finally:
        db.close()


class DeclarationIndex:
    def __init__(self, db):
        self.db = db
        self.pending = []
        self.hits = 0
        self.misses = 0


    def read_many(self, paths, parse_batch):
        results = [None] * len(paths)
        missing = []
        for position, path in enumerate(paths):
            key = None
            size = 0
            try:
                stat = path.stat()
                size = stat.st_size
                # The current parser distinguishes named light curves from cloned clips.
                key = ('clips-v4:'+str(path), stat.st_mtime_ns, stat.st_ctime_ns, size)
                row = self.db.execute(
                    'SELECT payload FROM declarations WHERE path=? AND mtime=? AND ctime=? AND size=?', key
                ).fetchone()
                if row is not None:
                    results[position] = json.loads(zlib.decompress(row[0]))
                    self.hits += 1
                    continue
            except (OSError, sqlite3.Error, ValueError, zlib.error):
                pass
            missing.append((position, path, key, size))
        self.misses = len(missing)
        if not missing:
            return results, 0
        # Balance large files across workers without changing original declaration order.
        missing.sort(key=lambda item: -item[3])
        parsed, workers = parse_batch([item[1] for item in missing], sum(item[3] for item in missing))
        for (position, _, key, _), result in zip(missing, parsed):
            results[position] = result
            if key is not None:
                self.pending.append((*key, zlib.compress(json.dumps(
                    result, ensure_ascii=False, separators=(',', ':')
                ).encode('utf-8'), 1)))
        self.flush()
        return results, workers

    def flush(self):
        if not self.pending:
            return
        try:
            with self.db:
                self.db.executemany('INSERT OR REPLACE INTO declarations VALUES (?, ?, ?, ?, ?)', self.pending)
        except sqlite3.Error:
            # A concurrent scan may hold the write lock. Results remain valid.
            pass
        finally:
            self.pending.clear()

