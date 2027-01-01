def solve(record):
    name = record.get("name")
    if not isinstance(name,str) or not name:
        raise ValueError("name")
    return {"name":name, "note":record.get("note") or ""}
