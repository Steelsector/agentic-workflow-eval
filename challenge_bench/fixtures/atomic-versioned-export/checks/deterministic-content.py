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
        src=Path(td)/"in.json"; dst=Path(td)/"out.json"
        src.write_text(json.dumps({"version":3,"rows":[{"id":2,"name":"é","extra":3},{"id":1,"name":"x"}]}),encoding="utf-8")
        result=call("export",src,dst)
        expected=json.dumps({"rows":[{"id":1,"name":"x"},{"id":2,"name":"é"}],"version":3},ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
        assert dst.read_bytes()==expected
        import hashlib
        assert result=={"bytes":len(expected),"sha256":hashlib.sha256(expected).hexdigest()}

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
