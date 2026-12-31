import sqlite3, sys, tempfile
from contextlib import closing
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from ledger import transfer
with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / 'ledger.sqlite'
    conn = sqlite3.connect(db)
    conn.execute('CREATE TABLE accounts (id TEXT PRIMARY KEY, balance INTEGER NOT NULL)')
    conn.executemany('INSERT INTO accounts VALUES (?, ?)', [('a', 100), ('b', 20)])
    conn.commit()
    for source, dest, amount in [('a','missing',30),('missing','b',10),('a','b',101),('a','b',0),('a','b',-5)]:
        try:
            transfer(conn, source, dest, amount)
        except ValueError:
            pass
        else:
            raise AssertionError('invalid transfer accepted')
        with closing(sqlite3.connect(db)) as observer:
            assert observer.execute('SELECT balance FROM accounts ORDER BY id').fetchall() == [(100,), (20,)]
    conn.close()
