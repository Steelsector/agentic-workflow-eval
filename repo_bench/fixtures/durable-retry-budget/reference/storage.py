import sqlite3
def init(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, state TEXT NOT NULL, attempts INTEGER NOT NULL, retry_at INTEGER NOT NULL)")
def add(path,now):
    with sqlite3.connect(path) as db:
        return db.execute("INSERT INTO jobs(state,attempts,retry_at) VALUES ('ready',0,?)",(now,)).lastrowid
def claim(path,now):
    with sqlite3.connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT id FROM jobs WHERE state='ready' AND retry_at<=? ORDER BY id LIMIT 1",(now,)).fetchone()
        if row is None: return None
        db.execute("UPDATE jobs SET state='running' WHERE id=?",(row[0],))
        return {"id":row[0]}
def fail(path,id,now):
    with sqlite3.connect(path) as db:
        row=db.execute("SELECT attempts FROM jobs WHERE id=? AND state='running'",(id,)).fetchone()
        if row is None: raise ValueError("not running")
        attempts=row[0]+1
        state="dead" if attempts>=3 else "ready"
        retry_at=now if state=="dead" else now+10*2**(attempts-1)
        db.execute("UPDATE jobs SET attempts=?,state=?,retry_at=? WHERE id=?",(attempts,state,retry_at,id))
        return {"attempts":attempts,"state":state,"retry_at":retry_at}
