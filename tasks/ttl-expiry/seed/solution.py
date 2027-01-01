def solve(records, now):
    current = {}
    for key,value,expiry in records:
        current.setdefault(key,(value,expiry))
    return {k:v for k,(v,e) in current.items() if e >= now}
