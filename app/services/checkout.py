from collections import Counter
from decimal import ROUND_HALF_UP, Decimal
from hashlib import sha256

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import normalize_email
from app.db_models.cart import CartItem
from app.db_models.order import CheckoutRequest, Order, OrderAddressExtra, OrderItem
from app.schemas.order import OrderCreate, OrderItemCreate
from app.services.catalog import current_price
from app.services.inventory import check_stock, lock_customer, lock_products, validate_product_size
from app.services.products import localized_value, normalize_product_language


def money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def create_order(
    db: Session, user_id: int, data: OrderCreate, lang: str, request_key: str | None
) -> Order:
    lock_customer(db, user_id)
    fingerprint = sha256(data.model_dump_json().encode()).hexdigest()
    if request_key:
        previous = db.get(CheckoutRequest, (user_id, request_key))
        if previous:
            if previous.fingerprint != fingerprint:
                raise HTTPException(409, "Order request has changed")
            return db.get(Order, previous.order_id)

    cart = db.scalars(select(CartItem).where(CartItem.userId == user_id)).all()
    lines = (
        data.items
        if data.items is not None
        else [
            OrderItemCreate(productId=row.productId, size=row.size, quantity=row.quantity)
            for row in cart
        ]
    )
    if not lines:
        raise HTTPException(400, "Order items are required")
    products = lock_products(db, {item.productId for item in lines})
    variants = Counter()
    counts = Counter()
    for item in lines:
        product = products[item.productId]
        size = validate_product_size(product, item.size)
        variants[(item.productId, size)] += item.quantity
        counts[item.productId] += item.quantity
    for product_id, count in counts.items():
        check_stock(products[product_id], count)

    billing = data.billingDetails.model_dump()
    billing["email"] = normalize_email(billing["email"])
    extra = {key: billing.pop(key) for key in ("companyName", "apartment", "province")}
    order = Order(userId=user_id, status="pending", paymentMethod=data.paymentMethod, **billing)
    if any(extra.values()):
        order.address_extra = OrderAddressExtra(**extra)
    subtotal = Decimal(0)
    for (product_id, size), quantity in variants.items():
        product = products[product_id]
        unit = money(Decimal(str(current_price(product))))
        amount = unit * quantity
        subtotal += amount
        order.items.append(
            OrderItem(
                productId=product_id,
                title=localized_value(product, "title", normalize_product_language(lang))[:160],
                image=product.images[0] if product.images else None,
                price=float(unit),
                size=size,
                quantity=quantity,
                subtotal=float(amount),
            )
        )
    vat = money(subtotal * Decimal("0.05"))
    order.subtotal = float(subtotal)
    order.shipping = 0
    order.vat = float(vat)
    order.total = float(subtotal + vat)
    for product_id, count in counts.items():
        products[product_id].quantity -= count
    for row in cart:
        removed = variants[(row.productId, row.size)]
        if removed >= row.quantity:
            db.delete(row)
        elif removed:
            row.quantity -= removed
    db.add(order)
    db.flush()
    if request_key:
        db.add(
            CheckoutRequest(
                user_id=user_id, key=request_key, fingerprint=fingerprint, order_id=order.id
            )
        )
    db.commit()
    return order
