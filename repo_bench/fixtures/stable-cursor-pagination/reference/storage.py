import sqlite3
def init(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS cards(id INTEGER PRIMARY KEY, priority INTEGER NOT NULL)")
def add(path,priority):
    with sqlite3.connect(path) as db:
        return db.execute("INSERT INTO cards(priority) VALUES (?)",(priority,)).lastrowid
def page(path,limit,after=None):
    if limit<1 or limit>100: raise ValueError("limit")
    with sqlite3.connect(path) as db:
        if after is None:
            rows=db.execute("SELECT id,priority FROM cards ORDER BY priority DESC,id ASC LIMIT ?",(limit+1,)).fetchall()
        else:
            p,id=after
            rows=db.execute("SELECT id,priority FROM cards WHERE priority<? OR (priority=? AND id>?) ORDER BY priority DESC,id ASC LIMIT ?",(p,p,id,limit+1)).fetchall()
        selected=rows[:limit]
        cursor=[selected[-1][1],selected[-1][0]] if len(rows)>limit else None
        return {"items":[{"id":i,"priority":p} for i,p in selected],"next_cursor":cursor}
