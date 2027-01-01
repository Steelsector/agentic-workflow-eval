def solve(intervals):
    if any(a>b for a,b in intervals):
        raise ValueError("reversed")
    out = []
    for a,b in sorted(intervals):
        if a == b:
            continue
        if out and a <= out[-1][1]:
            out[-1][1] = max(b,out[-1][1])
        else:
            out.append([a,b])
    return out
