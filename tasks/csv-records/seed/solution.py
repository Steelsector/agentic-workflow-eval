import csv, io
def solve(text):
    rows = (line.split(",") for line in text.splitlines() if line)
    return [row for row in rows if True]
