import json,sys,storage
path,action,*args=sys.argv[1:]
storage.init(path)
if action=="add": value={"id":storage.add(path,int(args[0]))}
elif action=="page":
    after=json.loads(args[1]) if len(args)>1 else None
    value=storage.page(path,int(args[0]),after)
else: raise SystemExit(2)
print(json.dumps(value))
