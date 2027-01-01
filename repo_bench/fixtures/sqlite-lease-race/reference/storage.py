import sqlite3

def init(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, payload TEXT NOT NULL, owner TEXT)")
def add(path,payload):
    with sqlite3.connect(path) as db:
        return db.execute("INSERT INTO jobs(payload) VALUES (?)",(payload,)).lastrowid
def claim(path,owner):
    with sqlite3.connect(path, timeout=5) as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT id,payload FROM jobs WHERE owner IS NULL ORDER BY id LIMIT 1").fetchone()
        if row is None: return None
        db.execute("UPDATE jobs SET owner=? WHERE id=?",(owner,row[0]))
        return {"id":row[0],"payload":row[1],"owner":owner}
