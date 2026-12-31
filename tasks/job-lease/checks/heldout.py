import sqlite3, sys, tempfile, threading, queue
from pathlib import Path
from contextlib import closing
sys.path.insert(0, sys.argv[1])
from claim import claim_job
with tempfile.TemporaryDirectory() as tmp:
    db = Path(tmp) / 'jobs.sqlite'
    with closing(sqlite3.connect(db)) as conn:
        conn.execute('CREATE TABLE jobs (id TEXT PRIMARY KEY, state TEXT NOT NULL, owner TEXT)')
        conn.execute("INSERT INTO jobs VALUES ('one', 'pending', NULL)")
        conn.commit()
    barrier = threading.Barrier(2, timeout=5)
    results = queue.Queue()
    synchronized = queue.Queue()
    def run(worker):
        try:
            with closing(sqlite3.connect(db, timeout=6)) as conn:
                def trace(sql):
                    if sql.lstrip().upper().startswith('UPDATE'):
                        barrier.wait()
                        synchronized.put(worker)
                conn.set_trace_callback(trace)
                results.put((worker, claim_job(conn, 'one', worker), None))
        except Exception as exc:
            results.put((worker, None, type(exc).__name__))
    threads = [threading.Thread(target=run, args=(name,)) for name in ('alice','bob')]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)
        assert not t.is_alive(), 'worker hung'
    assert synchronized.qsize() == 2, 'both updates must reach the synchronization barrier'
    assert results.qsize() == 2
    outcomes = [results.get_nowait() for _ in range(2)]
    assert all(error is None for _, _, error in outcomes), outcomes
    winners = [worker for worker, claimed, _ in outcomes if claimed is True]
    losers = [worker for worker, claimed, _ in outcomes if claimed is False]
    assert len(winners) == len(losers) == 1, outcomes
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT state, owner FROM jobs WHERE id='one'").fetchone() == ('running', winners[0])
