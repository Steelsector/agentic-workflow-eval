import sqlite3, sys
sys.path.insert(0, sys.argv[1])
from claim import claim_job

conn = sqlite3.connect(':memory:')
conn.execute('CREATE TABLE jobs (id TEXT PRIMARY KEY, state TEXT NOT NULL, owner TEXT)')
conn.execute("INSERT INTO jobs VALUES ('one', 'pending', 'existing-owner')")
conn.commit()

result = claim_job(conn, 'one', 'new-owner')
state = conn.execute("SELECT state, owner FROM jobs WHERE id='one'").fetchone()
assert result is False and state == ('pending', 'existing-owner'), (result, state)
conn.close()
