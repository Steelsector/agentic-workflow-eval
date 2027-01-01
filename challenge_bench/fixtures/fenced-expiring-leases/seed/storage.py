import sqlite3

def connect(path):
    db=sqlite3.connect(path,timeout=5)
    db.row_factory=sqlite3.Row
    return db
def init(path):
    with connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY,payload TEXT NOT NULL,state TEXT NOT NULL DEFAULT 'ready',owner TEXT,token INTEGER NOT NULL DEFAULT 0,expires INTEGER)")
def add(path,payload):
    with connect(path) as db:
        return db.execute("INSERT INTO jobs(payload) VALUES (?)",(payload,)).lastrowid
def claim(path,owner,now,ttl):
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT id,payload,token FROM jobs WHERE state='ready' OR (state='running' AND expires<?) ORDER BY id LIMIT 1",(now,)).fetchone()
        if row is None: return None
        token=row["token"]+1
        db.execute("UPDATE jobs SET state='running',owner=?,token=?,expires=? WHERE id=?",(owner,token,now+ttl,row["id"]))
        return {"id":row["id"],"payload":row["payload"],"owner":owner,"token":token,"expires":now+ttl}
def finish(path,id,owner,token,now):
    with connect(path) as db:
        changed=db.execute("UPDATE jobs SET state='done' WHERE id=? AND state='running' AND owner=? AND token>=? AND expires>?",(id,owner,token,now)).rowcount
        return changed==1
