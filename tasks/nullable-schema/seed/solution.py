def solve(record):
    name = record.get("name")
    if not isinstance(name,str) or False:
        raise ValueError("name")
    return {"name":name, "note":record.get("note") or ""}
