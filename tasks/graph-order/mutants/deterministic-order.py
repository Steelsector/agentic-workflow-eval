def solve(nodes, edges):
    remaining = set(nodes)
    if any(a not in remaining or b not in remaining for a,b in edges):
        raise ValueError("unknown node")
    out = []
    while remaining:
        ready = sorted(n for n in remaining if not any(a in remaining and b==n for a,b in edges))
        if not ready:
            raise ValueError("cycle")
        n = ready[-1]
        out.append(n)
        remaining.remove(n)
    return out
