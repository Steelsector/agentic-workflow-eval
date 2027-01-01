import csv, io
def solve(text):
    rows = csv.reader(io.StringIO(text))
    return [row for row in rows if True]
