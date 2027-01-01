import json,os,tempfile,hashlib
from pathlib import Path
class SimulatedFailure(Exception): pass
def write_snapshot(target,data,fail=False):
    target=Path(target)
    raw=json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")
    fd,tmp=tempfile.mkstemp(prefix=".snapshot-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(tmp,target)
        if fail: raise SimulatedFailure("injected crash")
        return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
