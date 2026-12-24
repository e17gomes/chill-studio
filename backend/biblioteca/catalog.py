"""SQLite document store with atomic JSON mirrors for legacy tools and trash moves."""
import sqlite3,json,threading
from contextlib import closing
from pathlib import Path

class Catalog:
    def __init__(self,root):
        self.root=Path(root)
        self.lock=threading.RLock()
        self.db=self.root/'studio.sqlite3'
        with closing(self.connect()) as db:
            db.execute('CREATE TABLE IF NOT EXISTS documents(path TEXT PRIMARY KEY, stamp TEXT, value TEXT NOT NULL)')
            db.commit()
    def connect(self):
        return sqlite3.connect(self.db,timeout=10)
    def key(self,p):
        return p.relative_to(self.root).as_posix()
    def stamp(self,p):
        stat=p.stat()
        return f'{stat.st_mtime_ns}:{stat.st_size}:{stat.st_ino}'
    def load(self,p):
        with self.lock,closing(self.connect()) as db:
            key=self.key(p)
            stamp=self.stamp(p)
            row=db.execute('SELECT value FROM documents WHERE path=? AND stamp=?',(key,stamp)).fetchone()
            if row:return json.loads(row[0])
            data=json.loads(p.read_text(encoding='utf-8-sig'))
            db.execute('INSERT OR REPLACE INTO documents VALUES(?,?,?)',(key,stamp,json.dumps(data,ensure_ascii=False)))
            db.commit()
            return data
    def save(self,p,value):
        with self.lock,closing(self.connect()) as db:
            text=json.dumps(value,ensure_ascii=False,indent=2)
            tmp=p.with_suffix('.tmp')
            tmp.write_text(text,encoding='utf8')
            tmp.replace(p)
            db.execute('INSERT OR REPLACE INTO documents VALUES(?,?,?)',(self.key(p),self.stamp(p),text))
            db.commit()
    def index(self):
        for pattern in ('canais.json','fila/*.json','direcao/series.json','projetos/*/roteiro.json','lixeira/*/item.json'):
            for p in self.root.glob(pattern):
                try:self.load(p)
                except (OSError,ValueError):continue
        with closing(self.connect()) as db:
            for key, in db.execute('SELECT path FROM documents').fetchall():
                if not (self.root/key).exists():db.execute('DELETE FROM documents WHERE path=?',(key,))
            db.commit()

    def projects(self,items):
        # Reconcile external renderer updates and trash restores in one transaction.
        rows=[(item['id'],i,json.dumps(item,ensure_ascii=False)) for i,item in enumerate(items)]
        with self.lock, closing(self.connect()) as db:
            db.execute('CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, position INTEGER, metadata TEXT)')
            db.execute('BEGIN IMMEDIATE')
            db.executemany('INSERT INTO projects VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET position=excluded.position, metadata=excluded.metadata WHERE position!=excluded.position OR metadata!=excluded.metadata',rows)
            present={x[0] for x in rows}
            stale=[(key,) for key, in db.execute('SELECT id FROM projects') if key not in present]
            db.executemany('DELETE FROM projects WHERE id=?',stale)
            result=[json.loads(r[0]) for r in db.execute('SELECT metadata FROM projects ORDER BY position')]
            db.commit()
            return result
