import json,storage
def export(source,target,fail=False):
    with open(source,encoding="utf-8") as f: data=json.load(f)
    rows=data["rows"]
    # incorrectly accept duplicate IDs
    normalized=[{"id":r["id"],"name":r["name"]} for r in rows]
    return storage.write_snapshot(target,{"rows":normalized,"version":data["version"]},fail)
