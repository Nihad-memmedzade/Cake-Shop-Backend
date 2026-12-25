from app.services.pricing_rules import suggest_discount


def test_low_stock_never_discounts():
    assert suggest_discount(stock=2, sold_last_30_days=0) == (
        0,
        "Low stock - no additional discount",
    )


def test_high_stock_and_no_sales():
    assert suggest_discount(stock=21, sold_last_30_days=0)[0] == 10


def test_high_stock_with_few_sales():
    assert suggest_discount(stock=21, sold_last_30_days=3)[0] == 5


def test_normal_stock():
    assert suggest_discount(stock=12, sold_last_30_days=0)[0] == 0


def test_good_sales():
    assert suggest_discount(stock=21, sold_last_30_days=5)[0] == 0
