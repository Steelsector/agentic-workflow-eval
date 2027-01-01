import json, sqlite3, subprocess, sys, tempfile, time
from contextlib import closing
from pathlib import Path
repo=Path(sys.argv[1]).resolve()
class CandidateExecutionError(RuntimeError):
    pass

def command(*args):
    return subprocess.run([sys.executable,"-B",str(repo/"cli.py"),*map(str,args)],cwd=repo,capture_output=True,text=True,timeout=8)
def call(*args):
    p=command(*args)
    if p.returncode!=0: raise CandidateExecutionError(f"unexpected CLI exit {p.returncode}")
    return json.loads(p.stdout)
def direct(code,*args):
    p=subprocess.run([sys.executable,"-B","-c","import sys; sys.path.insert(0,sys.argv.pop(1)); import storage,json; "+code,str(repo),*map(str,args)],cwd=repo,capture_output=True,text=True,timeout=8)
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
        db=Path(td)/"stock.db"; source=Path(td)/"input.csv"
        source.write_text("sku,qty\nold,2\n"); assert call(db,"import",source)=={"inserted":1}
        source.write_text("sku,qty\nnew,3\nold,4\n")
        p=command(db,"import",source)
        assert p.returncode==3 and json.loads(p.stdout)=={"error":"invalid import"}
        assert query(db,"SELECT sku,qty FROM stock ORDER BY sku")==[("old",2)]
        source.write_text("sku,qty\nnew,3\nlate,-1\n")
        assert command(db,"import",source).returncode==3
        assert query(db,"SELECT sku,qty FROM stock ORDER BY sku")==[("old",2)]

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
