from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db_models.cart import CartItem
from app.db_models.product import Product
from app.services.inventory import check_stock, lock_customer, lock_products, validate_product_size
from app.services.products import product_to_dict


def cart_view(item: CartItem, product: Product, lang: str) -> dict:
    return {**product_to_dict(product, lang), "quantity": item.quantity, "selectedSize": item.size}


def list_items(db: Session, user_id: int, lang: str) -> list[dict]:
    query = (
        select(CartItem, Product)
        .join(Product, Product.id == CartItem.productId)
        .where(CartItem.userId == user_id)
        .order_by(CartItem.createdAt.desc(), CartItem.id)
    )
    return [cart_view(item, product, lang) for item, product in db.execute(query)]


def write_item(
    db: Session,
    user_id: int,
    product_id: int,
    size: str | None,
    quantity: int,
    lang: str,
    *,
    increment: bool,
) -> dict:
    lock_customer(db, user_id)
    product = lock_products(db, {product_id})[product_id]
    label = validate_product_size(product, size)
    rows = db.scalars(
        select(CartItem).where(CartItem.userId == user_id, CartItem.productId == product_id)
    ).all()
    item = next((row for row in rows if row.size == label), None)
    if item is None and not increment:
        raise HTTPException(404, "Product is not in cart")
    count = quantity + (item.quantity if increment and item else 0)
    check_stock(product, count + sum(row.quantity for row in rows if row is not item))
    if item is None:
        item = CartItem(userId=user_id, productId=product_id, size=label)
        db.add(item)
    item.quantity = count
    result = cart_view(item, product, lang)
    db.commit()
    return result


def delete_items(
    db: Session, user_id: int, product_id: int | None = None, size: str | None = None
) -> None:
    lock_customer(db, user_id)
    query = db.query(CartItem).filter(CartItem.userId == user_id)
    if product_id is not None:
        query = query.filter(
            CartItem.productId == product_id, CartItem.size == (size.strip() if size else None)
        )
    deleted = query.delete()
    if product_id is not None and not deleted:
        raise HTTPException(404, "Product is not in cart")
    db.commit()
