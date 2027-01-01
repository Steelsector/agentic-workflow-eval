import json,storage
def step(path,run,source):
    with open(source,encoding="utf-8") as f: pages=json.load(f)
    cur=storage.cursor(path,run)
    if cur is None: return {"cursor":None,"rows":0}
    page=pages[cur]
    return storage.apply_page(path,run,cur,page["next"],page["rows"])
