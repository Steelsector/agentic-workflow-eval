import sqlite3
class Conflict(Exception): pass
def init(path):
    with sqlite3.connect(path) as db:
        db.executescript("CREATE TABLE IF NOT EXISTS items(run TEXT,key TEXT,value TEXT,PRIMARY KEY(run,key)); CREATE TABLE IF NOT EXISTS cursors(run TEXT PRIMARY KEY,cursor TEXT); CREATE TABLE IF NOT EXISTS pages(run TEXT,cursor TEXT,PRIMARY KEY(run,cursor));")
def cursor(path,run):
    with sqlite3.connect(path) as db:
        row=db.execute("SELECT cursor FROM cursors WHERE run=?",(run,)).fetchone()
        return row[0] if row else "start"
def apply_page(path,run,current,next_cursor,rows):
    with sqlite3.connect(path,timeout=5) as db:
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT cursor FROM cursors WHERE run=?",(run,)).fetchone()
        if (old[0] if old else "start")!=current: raise Conflict("stale page")
        if next_cursor is not None and (next_cursor==current or db.execute("SELECT 1 FROM pages WHERE run=? AND cursor=?",(run,next_cursor)).fetchone()): raise Conflict("cursor cycle")
        for key,value in rows:
            previous=db.execute("SELECT value FROM items WHERE run=? AND key=?",(run,key)).fetchone()
            if previous:
                if previous[0]!=value: raise Conflict("conflicting duplicate")
            else: db.execute("INSERT INTO items VALUES (?,?,?)",(run,key,value))
        db.execute("INSERT INTO pages VALUES (?,?)",(run,current))
        db.execute("INSERT INTO cursors VALUES (?,?) ON CONFLICT(run) DO UPDATE SET cursor=excluded.cursor",(run,next_cursor))
        return {"cursor":next_cursor,"rows":len(rows)}
