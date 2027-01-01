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
    # A real SQLite writer lock creates contention without relying on a sleep in the defective implementation.
    code="""import sys,time,pathlib,json,sqlite3
sys.path.insert(0,sys.argv[1])
real_connect=sqlite3.connect
def observed_connect(*args,**kwargs):
    db=real_connect(*args,**kwargs)
    def entering_write(statement):
        sql=statement.lstrip().upper()
        # Observe lock acquisition/write intent, not the candidate's specific query or result.
        if sql.startswith(("BEGIN IMMEDIATE","BEGIN EXCLUSIVE","UPDATE ","INSERT ","DELETE ","REPLACE ","WITH ")):
            pathlib.Path(sys.argv[6]).touch()
    db.set_trace_callback(entering_write)
    return db
sqlite3.connect=observed_connect
import storage
pathlib.Path(sys.argv[4]).touch()
gate=pathlib.Path(sys.argv[3])
start=time.monotonic()
while not gate.exists():
    if time.monotonic()-start>5: raise RuntimeError("gate timeout")
    time.sleep(.005)
print(json.dumps(storage.claim(sys.argv[2],sys.argv[5])))
"""
    for _ in range(3):
        with tempfile.TemporaryDirectory() as td:
            db=Path(td)/"queue.db"; call(db,"add","one")
            gate=Path(td)/"go"
            procs=[]
            def wait_for(paths):
                end=time.monotonic()+5
                while not all(p.exists() for p in paths):
                    if any(proc.poll() is not None for _,_,proc,_ in procs):
                        raise CandidateExecutionError("claim worker exited before synchronization")
                    if time.monotonic()>=end: raise RuntimeError("contention readiness not confirmed")
                    time.sleep(.005)
            try:
                with closing(sqlite3.connect(db)) as lock:
                    lock.execute("BEGIN IMMEDIATE")
                    for owner in ("a","b"):
                        ready=Path(td)/owner
                        entered=Path(td)/(owner+"-sql")
                        proc=subprocess.Popen([sys.executable,"-B","-c",code,str(repo),str(db),str(gate),str(ready),owner,str(entered)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                        procs.append((ready,entered,proc,owner))
                    wait_for([ready for ready,_,_,_ in procs])
                    gate.touch()
                    wait_for([entered for _,entered,_,_ in procs])
                    lock.commit()
                results=[]
                for _,_,proc,owner in procs:
                    stdout,stderr=proc.communicate(timeout=6)
                    if proc.returncode!=0: raise CandidateExecutionError("claim worker failed")
                    results.append((owner,json.loads(stdout)))
                winners=[(owner,r) for owner,r in results if r is not None]
                assert len(winners)==1,"one job must have exactly one winner"
                requester,winner=winners[0]
                winner=fields(winner,id=int,payload=str,owner=str)
                assert winner["payload"]=="one" and winner["owner"]==requester
                assert query(db,"SELECT id,payload,owner FROM jobs")==[(winner["id"],winner["payload"],winner["owner"])]
            finally:
                for _,_,proc,_ in procs:
                    if proc.poll() is None: proc.kill()
                    proc.communicate()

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
