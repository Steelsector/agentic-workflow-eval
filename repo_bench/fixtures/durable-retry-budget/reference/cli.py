import json,sys,storage
path,action,*args=sys.argv[1:]
storage.init(path)
if action=="add": value={"id":storage.add(path,int(args[0]))}
elif action=="claim": value=storage.claim(path,int(args[0]))
elif action=="fail": value=storage.fail(path,int(args[0]),int(args[1]))
else: raise SystemExit(2)
print(json.dumps(value))
