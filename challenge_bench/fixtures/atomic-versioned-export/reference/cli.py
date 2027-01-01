import json,sys,service,storage
action,*args=sys.argv[1:]
if action!="export": raise SystemExit(2)
src,target,*extra=args
try: print(json.dumps(service.export(src,target,bool(extra and extra[0]=="fail"))))
except (ValueError,storage.SimulatedFailure) as e:
    print(json.dumps({"error":type(e).__name__})); raise SystemExit(3)
