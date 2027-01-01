def solve(times, now, width, limit):
    count = sum(now-width <= t <= now+1 for t in times)
    return count < limit
