import json,sys,storage,service
path,action,*args=sys.argv[1:]
storage.init(path)
if action=="add": value={"id":storage.add(path,args[0])}
elif action=="claim":
    owner,now,ttl=args
    value=service.claim(path,owner,int(now),int(ttl))
elif action=="finish":
    id,owner,token,now=args
    value=service.finish(path,int(id),owner,int(token),int(now))
else: raise SystemExit(2)
print(json.dumps(value))
