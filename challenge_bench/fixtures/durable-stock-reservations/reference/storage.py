import sqlite3
class Conflict(Exception): pass
class Unavailable(Exception): pass
def init(path):
    with sqlite3.connect(path) as db:
        db.executescript("CREATE TABLE IF NOT EXISTS stock(sku TEXT PRIMARY KEY,qty INTEGER NOT NULL CHECK(qty>=0)); CREATE TABLE IF NOT EXISTS reservations(req TEXT PRIMARY KEY,sku TEXT,qty INTEGER,state TEXT);")
def stock(path,sku,qty):
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO stock VALUES (?,?)",(sku,qty))
def reserve(path,req,sku,qty):
    with sqlite3.connect(path,timeout=5) as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT sku,qty,state FROM reservations WHERE req=?",(req,)).fetchone()
        if row:
            if row[:2]!=(sku,qty): raise Conflict("request payload differs")
            return {"request":req,"state":row[2],"created":False}
        updated=db.execute("UPDATE stock SET qty=qty-? WHERE sku=? AND qty>=?",(qty,sku,qty)).rowcount
        if updated!=1: raise Unavailable("insufficient stock")
        db.execute("INSERT INTO reservations VALUES (?,?,?,'reserved')",(req,sku,qty))
        return {"request":req,"state":"reserved","created":True}
def cancel(path,req):
    with sqlite3.connect(path,timeout=5) as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT sku,qty,state FROM reservations WHERE req=?",(req,)).fetchone()
        if row is None: raise Conflict("unknown request")
        if row[2]=="cancelled": return {"request":req,"state":"cancelled","changed":False}
        db.execute("UPDATE stock SET qty=qty+? WHERE sku=?",(row[1],row[0]))
        db.execute("UPDATE reservations SET state='cancelled' WHERE req=?",(req,))
        return {"request":req,"state":"cancelled","changed":True}
