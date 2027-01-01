import json, sqlite3, subprocess, sys, tempfile, time
from contextlib import closing
from pathlib import Path
repo=Path(sys.argv[1]).resolve()
class CandidateExecutionError(RuntimeError):
    pass

def fields(value, **expected):
    if not isinstance(value,dict) or any(key not in value or type(value[key]) not in (types if isinstance(types,tuple) else (types,)) for key,types in expected.items()):
        raise CandidateExecutionError("candidate returned an invalid object shape")
    return value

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
        db=Path(td)/"page.db"
        ids=[fields(call(db,"add",p),id=int)["id"] for p in (9,9,9,5,5)]
        code="print(json.dumps(storage.page(sys.argv[1],2,json.loads(sys.argv[2]))))"
        a=fields(direct("print(json.dumps(storage.page(sys.argv[1],2)))",db),items=list,next_cursor=(list,type(None)))
        b=fields(direct(code,db,json.dumps(a["next_cursor"])),items=list,next_cursor=(list,type(None)))
        c=fields(direct(code,db,json.dumps(b["next_cursor"])),items=list,next_cursor=(list,type(None))) if b["next_cursor"] is not None else {"items":[],"next_cursor":None}
        assert [fields(r,id=int)["id"] for r in a["items"]+b["items"]+c["items"]]==ids
        assert c["next_cursor"] is None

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
