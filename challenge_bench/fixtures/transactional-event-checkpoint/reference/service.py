import storage
def apply(path,stream,seq,delta,fail=False):
    if not stream or seq<1: raise ValueError("invalid event")
    return storage.apply(path,stream,seq,delta,fail)
