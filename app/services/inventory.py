from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db_models.product import Product
from app.db_models.user import User


def lock_customer(db: Session, user_id: int) -> None:
    db.execute(select(User.id).where(User.id == user_id).with_for_update()).scalar_one()


def lock_products(db: Session, ids: set[int]) -> dict[int, Product]:
    query = select(Product).where(Product.id.in_(ids)).order_by(Product.id).with_for_update()
    products = {p.id: p for p in db.scalars(query.execution_options(populate_existing=True))}
    if missing := ids - products.keys():
        raise HTTPException(404, f"Product {min(missing)} not found")
    return products


def product_sizes(product) -> list[dict]:
    raw = product.get("sizes") if isinstance(product, dict) else product.sizes
    sizes = []
    for index, value in enumerate(raw or [], 1):
        if isinstance(value, str):
            value = {"label": value}
        if isinstance(value, dict) and isinstance(value.get("label"), str):
            label = value["label"].strip()
            if label:
                sizes.append({**value, "id": value.get("id") or index, "label": label})
    return sizes


def validate_product_size(product, size: str | None) -> str | None:
    labels = [s["label"] for s in product_sizes(product)]
    if not labels and size is None:
        return None
    if size:
        for label in labels:
            if size.strip().casefold() == label.casefold():
                return label
    raise HTTPException(
        422, {"message": "Invalid product size", "selectedSize": size, "availableSizes": labels}
    )


def check_stock(product: Product, quantity: int) -> None:
    if quantity < 1:
        raise HTTPException(422, "Quantity must be positive")
    if quantity > product.quantity:
        raise HTTPException(
            409,
            {
                "message": "Insufficient stock",
                "productId": product.id,
                "available": product.quantity,
            },
        )
