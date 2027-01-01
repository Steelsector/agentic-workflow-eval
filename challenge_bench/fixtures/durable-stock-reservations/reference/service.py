import storage
def reserve(path,req,sku,qty):
    if not req or not sku or qty<=0: raise ValueError("invalid reservation")
    return storage.reserve(path,req,sku,qty)
def cancel(path,req):
    return storage.cancel(path,req)
