def solve(invoices,payment):
    if payment < 0:
        raise ValueError("negative")
    remaining=[]
    for amount in invoices:
        applied=min(amount,payment)
        remaining.append(amount-applied)
        payment -= applied
    return [remaining,payment]
