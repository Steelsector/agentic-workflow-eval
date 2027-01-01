import sqlite3
class Conflict(Exception): pass
def init(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, idem TEXT UNIQUE, body TEXT NOT NULL)")
def enqueue(path,key,body):
    with sqlite3.connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT id,body FROM messages WHERE idem=?",(key,)).fetchone()
        if old:
            if old[1]!=body: raise Conflict("idempotency key already used")
            db.execute("DELETE FROM messages WHERE idem=?",(key,))
            return {"id":db.execute("INSERT INTO messages(idem,body) VALUES (?,?)",(key,body)).lastrowid,"created":True}
        return {"id":db.execute("INSERT INTO messages(idem,body) VALUES (?,?)",(key,body)).lastrowid,"created":True}
