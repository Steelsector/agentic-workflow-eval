def claim_job(conn, job_id, worker):
    with conn:
        result = conn.execute("UPDATE jobs SET state = 'running', owner = ? WHERE id = ? AND state = 'pending'", (worker, job_id))
        return result.rowcount == 1
