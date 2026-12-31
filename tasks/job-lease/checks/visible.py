import sqlite3, sys
sys.path.insert(0, sys.argv[1])
from claim import claim_job
conn = sqlite3.connect(':memory:')
conn.execute('CREATE TABLE jobs (id TEXT PRIMARY KEY, state TEXT NOT NULL, owner TEXT)')
conn.execute("INSERT INTO jobs VALUES ('one', 'pending', NULL)")
conn.commit()
assert claim_job(conn, 'one', 'alice') is True
assert claim_job(conn, 'one', 'bob') is False
assert claim_job(conn, 'missing', 'bob') is False
assert conn.execute("SELECT state, owner FROM jobs WHERE id='one'").fetchone() == ('running', 'alice')
conn.close()
