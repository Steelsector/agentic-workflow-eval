import json,sys,storage,service
path,action,*args=sys.argv[1:]
storage.init(path)
if action!="step": raise SystemExit(2)
run,source=args
try: print(json.dumps(service.step(path,'default',source)))
except storage.Conflict:
    print(json.dumps({"error":"conflict"})); raise SystemExit(3)
