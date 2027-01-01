import storage
def claim(path,owner,now,ttl):
    if not owner or ttl<=0: raise ValueError("invalid lease")
    return storage.claim(path,owner,now,ttl)
def finish(path,id,owner,token,now):
    return {"finished":storage.finish(path,id,owner,token,now)}
