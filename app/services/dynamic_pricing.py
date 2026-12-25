from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.constants import COMPLETED_ORDER_STATUSES
from app.db_models.order import Order, OrderItem
from app.db_models.product import Product
from app.services.pricing_rules import suggest_discount


def pricing_suggestion(product: Product, sold: int) -> dict:
    discount, reason = suggest_discount(product.quantity, sold)
    return {
        "product_id": product.id,
        "title": product.title,
        "original_price": product.price,
        "suggested_price": round(product.price * (100 - discount) / 100, 2),
        "discount_percent": discount,
        "stock": product.quantity,
        "sold_last_30_days": sold,
        "reason": reason,
    }


def pricing_suggestions(db: Session, products: list[Product]) -> list[dict]:
    since = datetime.now(timezone.utc) - timedelta(days=30)
    query = (
        select(OrderItem.productId, func.sum(OrderItem.quantity))
        .join(Order, Order.id == OrderItem.orderId)
        .where(
            Order.status.in_(COMPLETED_ORDER_STATUSES),
            Order.createdAt >= since,
            OrderItem.productId.in_([p.id for p in products]),
        )
        .group_by(OrderItem.productId)
    )
    sales = dict(db.execute(query).all())
    return [pricing_suggestion(product, int(sales.get(product.id, 0))) for product in products]


def calculate_dynamic_price(db: Session, product: Product):
    return pricing_suggestions(db, [product])[0]
