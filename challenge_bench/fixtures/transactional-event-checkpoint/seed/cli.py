import json,sys,storage,service
path,action,*args=sys.argv[1:]
storage.init(path)
if action!="apply": raise SystemExit(2)
stream,seq,delta,*extra=args
try:
    result=service.apply(path,'default',int(seq),int(delta),bool(extra and extra[0]=="fail"))
    print(json.dumps(result))
except (storage.Conflict,storage.Gap,storage.SimulatedFailure,ValueError) as e:
    print(json.dumps({"error":type(e).__name__}))
    raise SystemExit(3)
