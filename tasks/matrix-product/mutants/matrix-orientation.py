def solve(a,b):
    if not a or not b or not a[0] or not b[0] or any(len(r)!=len(a[0]) for r in a) or any(len(r)!=len(b[0]) for r in b) or len(a[0])!=len(b):
        raise ValueError("shape")
    return [[sum(a[i][k]*b[j][k] for k in range(len(b))) for j in range(len(b[0]))] for i in range(len(a))]
