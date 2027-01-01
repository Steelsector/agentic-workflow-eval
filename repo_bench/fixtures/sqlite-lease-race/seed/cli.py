import json,sys,storage
path,action,*args=sys.argv[1:]
storage.init(path)
if action=="add": value={"id":storage.add(path,args[0])}
elif action=="claim": value=storage.claim(path,"default")
else: raise SystemExit(2)
print(json.dumps(value))
