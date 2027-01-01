def solve(times, now, width, limit):
    count = sum(now-width <= t <= now for t in times)
    return count < limit
