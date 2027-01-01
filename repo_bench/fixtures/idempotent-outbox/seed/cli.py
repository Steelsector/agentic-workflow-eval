import json,sys,storage
path,action,*args=sys.argv[1:]
storage.init(path)
if action!="enqueue": raise SystemExit(2)
try: value=storage.enqueue(path,*args)
except storage.Conflict:
    print(json.dumps({"error":"conflict"}))
    raise SystemExit(0)
print(json.dumps(value))
