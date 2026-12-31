def claim_job(conn, job_id, worker):
    row = conn.execute('SELECT state FROM jobs WHERE id = ?', (job_id,)).fetchone()
    if row is None or row[0] != 'pending':
        return False
    conn.execute("UPDATE jobs SET state = 'running', owner = ? WHERE id = ?", (worker, job_id))
    conn.commit()
    return True
