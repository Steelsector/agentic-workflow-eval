def solve(stock, orders):
    next_stock = stock
    for sku,q in orders:
        if q < 0 or sku not in next_stock or q > next_stock[sku]:
            raise ValueError("invalid order")
        next_stock[sku] = stock[sku] - q
    return next_stock
