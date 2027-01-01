def solve(messages, limit):
    if limit < 0:
        raise ValueError("negative limit")
    return [m for m in messages if len(m.encode("utf-8")) <= limit]
