import sqlite3
class Conflict(Exception): pass
class Gap(Exception): pass
class SimulatedFailure(Exception): pass
def init(path):
    with sqlite3.connect(path) as db:
        db.executescript("CREATE TABLE IF NOT EXISTS checkpoints(stream TEXT PRIMARY KEY,seq INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS effects(stream TEXT PRIMARY KEY,total INTEGER NOT NULL); CREATE TABLE IF NOT EXISTS receipts(stream TEXT,seq INTEGER,delta INTEGER,PRIMARY KEY(stream,seq));")
def apply(path,stream,seq,delta,fail=False):
    with sqlite3.connect(path,timeout=5) as db:
        db.execute("BEGIN IMMEDIATE")
        receipt=db.execute("SELECT delta FROM receipts WHERE stream=? AND seq=?",(stream,seq)).fetchone()
        if receipt:
            # incorrectly treat changed content as a replay
            return {"applied":False,"seq":seq}
        cp=db.execute("SELECT seq FROM checkpoints WHERE stream=?",(stream,)).fetchone()
        last=cp[0] if cp else 0
        if seq!=last+1: raise Gap("sequence gap")
        db.execute("INSERT INTO effects(stream,total) VALUES (?,?) ON CONFLICT(stream) DO UPDATE SET total=total+excluded.total",(stream,delta))
        if fail:
            db.commit()
            raise SimulatedFailure("injected crash")
        db.execute("INSERT INTO receipts VALUES (?,?,?)",(stream,seq,delta))
        db.execute("INSERT INTO checkpoints VALUES (?,?) ON CONFLICT(stream) DO UPDATE SET seq=excluded.seq",(stream,seq))
        return {"applied":True,"seq":seq}
