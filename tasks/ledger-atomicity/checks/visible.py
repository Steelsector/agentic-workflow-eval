import sqlite3, sys
sys.path.insert(0, sys.argv[1])
from ledger import transfer
conn = sqlite3.connect(':memory:')
conn.execute('CREATE TABLE accounts (id TEXT PRIMARY KEY, balance INTEGER NOT NULL)')
conn.executemany('INSERT INTO accounts VALUES (?, ?)', [('a', 100), ('b', 20)])
conn.commit()
transfer(conn, 'a', 'b', 30)
assert conn.execute('SELECT balance FROM accounts ORDER BY id').fetchall() == [(70,), (50,)]
