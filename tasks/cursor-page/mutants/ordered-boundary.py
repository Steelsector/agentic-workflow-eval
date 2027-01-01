def solve(rows, cursor, limit):
    if limit <= 0:
        raise ValueError("limit")
    ordered = sorted(rows)
    return [r for r in ordered if cursor is None or r >= cursor][:limit]
