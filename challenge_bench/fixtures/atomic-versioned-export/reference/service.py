import json,storage
def export(source,target,fail=False):
    with open(source,encoding="utf-8") as f: data=json.load(f)
    rows=data["rows"]
    if len({r["id"] for r in rows})!=len(rows): raise ValueError("duplicate ID")
    normalized=[{"id":r["id"],"name":r["name"]} for r in sorted(rows,key=lambda r:r["id"])]
    return storage.write_snapshot(target,{"rows":normalized,"version":data["version"]},fail)
