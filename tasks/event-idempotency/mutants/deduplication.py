def solve(events):
    totals, seen = {}, {}
    for ident,account,delta in events:
        if ident in seen:
            if seen[ident] != (account,delta):
                raise ValueError("conflict")
            totals[account] = totals.get(account,0) + delta
            continue
        seen[ident] = (account,delta)
        totals[account] = totals.get(account,0) + delta
    return totals
