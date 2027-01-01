import json, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
from contextlib import closing
repo=Path(sys.argv[1]).resolve()
class CandidateExecutionError(RuntimeError):
    pass

def command(*args):
    return subprocess.run([sys.executable,"-B",str(repo/"cli.py"),*map(str,args)],cwd=repo,capture_output=True,text=True,timeout=10)
def call(*args):
    p=command(*args)
    if p.returncode!=0: raise CandidateExecutionError(f"unexpected CLI exit {p.returncode}")
    return json.loads(p.stdout)
def direct(code,*args):
    p=subprocess.run([sys.executable,"-B","-c","import sys; sys.path.insert(0,sys.argv.pop(1)); import storage,json\n"+code,str(repo),*map(str,args)],cwd=repo,capture_output=True,text=True,timeout=10)
    if p.returncode!=0: raise CandidateExecutionError(f"unexpected storage subprocess exit {p.returncode}")
    return json.loads(p.stdout)
def query(db, sql):
    with closing(sqlite3.connect(db)) as c:
        try: return c.execute(sql).fetchall()
        except sqlite3.OperationalError as exc:
            if str(exc).startswith(("no such table:","no such column:")):
                raise CandidateExecutionError("candidate database schema does not satisfy the contract") from exc
            raise

def check():
    with tempfile.TemporaryDirectory() as td:
        db=Path(td)/"events.db"; code="try:\n print(json.dumps(storage.apply(sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]),sys.argv[5]=='true')))\nexcept storage.SimulatedFailure: print(json.dumps({'error':'SimulatedFailure'}))"
        call(db,"apply","default",1,2)
        result=direct(code,db,"default",2,3,"true")
        assert result=={"error":"SimulatedFailure"}
        assert query(db,"SELECT total FROM effects")==[(2,)]
        assert query(db,"SELECT seq FROM checkpoints")==[(1,)]
        assert query(db,"SELECT seq FROM receipts ORDER BY seq")==[(1,)]
        assert direct(code,db,"default",2,3,"false")=={"applied":True,"seq":2}
        assert query(db,"SELECT total FROM effects")==[(5,)]

try:
    check()
except AssertionError as e:
    print(json.dumps({"protocol":1,"status":"mismatch","message":str(e)}))
    sys.exit(1)
except (CandidateExecutionError, json.JSONDecodeError, subprocess.TimeoutExpired) as e:
    print(json.dumps({"protocol":1,"status":"candidate_error","kind":type(e).__name__}))
    sys.exit(1)
except Exception as e:
    print(json.dumps({"protocol":1,"status":"error","kind":type(e).__name__}))
    sys.exit(2)
else:
    print(json.dumps({"protocol":1,"status":"pass"}))
