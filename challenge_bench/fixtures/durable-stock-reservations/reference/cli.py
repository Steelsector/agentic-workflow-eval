import json,sys,storage,service
path,action,*args=sys.argv[1:]
storage.init(path)
try:
    if action=="stock": storage.stock(path,args[0],int(args[1])); value={"stocked":True}
    elif action=="reserve": value=service.reserve(path,args[0],args[1],int(args[2]))
    elif action=="cancel": value=service.cancel(path,args[0])
    else: raise SystemExit(2)
    print(json.dumps(value))
except (storage.Conflict,storage.Unavailable,ValueError) as e:
    print(json.dumps({"error":type(e).__name__})); raise SystemExit(3)
