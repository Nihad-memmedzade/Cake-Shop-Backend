def suggest_discount(stock: int, sold_last_30_days: int) -> tuple[int, str]:
    if stock <= 5:
        return 0, "Low stock - no additional discount"
    if stock > 20 and sold_last_30_days == 0:
        return 10, "High stock and no recent sales"
    if stock > 20 and sold_last_30_days < 5:
        return 5, "High stock and low sales"
    return 0, "Normal stock and sales conditions"
