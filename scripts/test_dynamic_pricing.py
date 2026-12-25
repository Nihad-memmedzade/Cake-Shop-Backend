from app.database import SessionLocal
from app.db_models.product import Product
from app.services.dynamic_pricing import calculate_dynamic_price


def test_dynamic_pricing():
    db = SessionLocal()

    try:
        product = db.query(Product).filter(Product.id == 2).first()

        if product is None:
            print("Product not found!")
            return

        result = calculate_dynamic_price(db, product)

        print("\n===== DYNAMIC PRICING TEST =====")

        for key, value in result.items():
            print(f"{key}: {value}")

    finally:
        db.close()


if __name__ == "__main__":
    test_dynamic_pricing()
