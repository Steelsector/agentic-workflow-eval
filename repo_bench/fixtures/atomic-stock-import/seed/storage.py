import sqlite3
def init(path):
    with sqlite3.connect(path) as db:
        db.execute("CREATE TABLE IF NOT EXISTS stock(sku TEXT PRIMARY KEY, qty INTEGER NOT NULL CHECK(qty>=0))")
def import_rows(path,rows):
    with sqlite3.connect(path) as db:
        for row in rows:
            db.execute("INSERT INTO stock(sku,qty) VALUES (?,?)",row)
            db.commit()
    return len(rows)
