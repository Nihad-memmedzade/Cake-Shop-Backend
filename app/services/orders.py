from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db_models import Order, OrderItem
from app.services.products import localized_value, normalize_product_language


def customer_orders(user_id: int):
    return (
        select(Order)
        .where(Order.userId == user_id)
        .options(
            joinedload(Order.address_extra), selectinload(Order.items).joinedload(OrderItem.product)
        )
        .order_by(Order.createdAt.desc(), Order.id.desc())
    )


def order_view(order: Order, lang: str) -> dict:
    language = normalize_product_language(lang)
    items = [
        {
            **{
                field: getattr(item, field)
                for field in ("id", "productId", "image", "price", "quantity", "size", "subtotal")
            },
            "title": localized_value(item.product, "title", language)
            if item.product
            else item.title,
        }
        for item in order.items
    ]
    return {
        "id": order.id,
        "status": order.status,
        "companyName": order.address_extra.companyName if order.address_extra else "",
        "apartment": order.address_extra.apartment if order.address_extra else "",
        "province": order.address_extra.province if order.address_extra else "",
        "firstName": order.firstName,
        "lastName": order.lastName,
        "country": order.country,
        "city": order.city,
        "streetAddress": order.streetAddress,
        "postcode": order.postcode,
        "phone": order.phone,
        "email": order.email,
        "paymentMethod": order.paymentMethod,
        "subtotal": order.subtotal,
        "shipping": order.shipping,
        "vat": order.vat,
        "total": order.total,
        "createdAt": order.createdAt.isoformat() if order.createdAt else "",
        "items": items,
    }


def order_history(db: Session, user_id: int, lang: str) -> list[dict]:
    return [order_view(order, lang) for order in db.scalars(customer_orders(user_id))]


def get_order(db: Session, user_id: int, order_id: int, lang: str) -> dict:
    order = db.scalar(customer_orders(user_id).where(Order.id == order_id))
    if order is None:
        raise HTTPException(404, "Order not found")
    return order_view(order, lang)
