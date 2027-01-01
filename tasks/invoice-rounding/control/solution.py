from decimal import Decimal, ROUND_HALF_UP
def solve(lines, discount_pct):
    if not 0 <= discount_pct <= 100 or any(q < 0 or p < 0 for q,p in lines):
        raise ValueError("invalid invoice")
    subtotal = sum(q*p for q,p in lines)
    amount = Decimal(subtotal)*(100-discount_pct)/100
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
