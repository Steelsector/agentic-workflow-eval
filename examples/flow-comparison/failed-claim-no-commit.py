import sqlite3, sys
sys.path.insert(0, sys.argv[1])
from claim import claim_job

conn = sqlite3.connect(':memory:')
conn.execute('CREATE TABLE jobs (id TEXT PRIMARY KEY, state TEXT NOT NULL, owner TEXT)')
conn.execute('CREATE TABLE audit (msg TEXT)')
conn.execute("INSERT INTO jobs VALUES ('one', 'running', 'existing-owner')")
conn.commit()
for job_id in ('missing', 'one'):
    conn.execute("INSERT INTO audit VALUES ('uncommitted')")
    result = claim_job(conn, job_id, 'new-owner')
    conn.rollback()
    audit_rows = conn.execute('SELECT msg FROM audit').fetchall()
    assert result is False and audit_rows == [], (job_id, result, audit_rows)
conn.close()
