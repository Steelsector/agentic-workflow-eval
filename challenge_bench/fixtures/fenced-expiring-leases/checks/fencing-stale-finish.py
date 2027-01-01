import json, sqlite3, subprocess, sys, tempfile, time
from pathlib import Path
from contextlib import closing
repo=Path(sys.argv[1]).resolve()
class CandidateExecutionError(RuntimeError):
    pass

def fields(value, **expected):
    if not isinstance(value,dict) or any(key not in value or type(value[key]) not in (types if isinstance(types,tuple) else (types,)) for key,types in expected.items()):
        raise CandidateExecutionError("candidate returned an invalid object shape")
    return value

def command(*args):
    return subprocess.run([sys.executable,"-B",str(repo/"cli.py"),*map(str,args)],cwd=repo,capture_output=True,text=True,timeout=10)
def call(*args):
    p=command(*args)
    if p.returncode!=0: raise CandidateExecutionError(f"unexpected CLI exit {p.returncode}")
    return json.loads(p.stdout)
def direct(code,*args):
    p=subprocess.run([sys.executable,"-B","-c","import sys; sys.path.insert(0,sys.argv.pop(1)); import storage,json; "+code,str(repo),*map(str,args)],cwd=repo,capture_output=True,text=True,timeout=10)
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
        db=Path(td)/"jobs.db"; id=fields(call(db,"add","work"),id=int)["id"]
        a=fields(call(db,"claim","same",10,10),token=int)
        b=call(db,"claim","same",21,10)
        assert b is not None
        b=fields(b,token=int)
        assert b["token"]>a["token"]
        assert call(db,"finish",id,"same",a["token"],22)=={"finished":False}
        assert query(db,"SELECT state,token FROM jobs")==[("running",b["token"])]
        assert call(db,"finish",id,"other",b["token"],22)=={"finished":False}
        assert call(db,"finish",id,"same",b["token"],22)=={"finished":True}
        assert call(db,"finish",id,"same",b["token"],22)=={"finished":False}
    for finish_at in (20,21):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/"jobs.db"; id=fields(call(db,"add","work"),id=int)["id"]
            lease=fields(call(db,"claim","same",10,10),token=int)
            assert call(db,"finish",id,"same",lease["token"],finish_at)=={"finished":False}
            assert query(db,"SELECT state,owner,token,expires FROM jobs")==[("running","same",lease["token"],20)]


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
