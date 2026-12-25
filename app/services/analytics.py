from datetime import datetime, time, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.constants import COMPLETED_ORDER_STATUSES
from app.db_models.order import Order, OrderItem
from app.db_models.product import Product


def get_analytics_overview(db: Session) -> dict:
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)

    total_orders = db.query(func.count(Order.id)).scalar() or 0
    completed_orders = (
        db.query(func.count(Order.id)).filter(Order.status.in_(COMPLETED_ORDER_STATUSES)).scalar()
        or 0
    )
    pending_orders = db.query(func.count(Order.id)).filter(Order.status == "pending").scalar() or 0
    total_revenue = (
        db.query(func.coalesce(func.sum(Order.total), 0))
        .filter(Order.status.in_(COMPLETED_ORDER_STATUSES))
        .scalar()
        or 0
    )
    revenue_last_30_days = (
        db.query(func.coalesce(func.sum(Order.total), 0))
        .filter(
            Order.status.in_(COMPLETED_ORDER_STATUSES),
            Order.createdAt >= thirty_days_ago,
        )
        .scalar()
        or 0
    )
    units_sold = (
        db.query(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, Order.id == OrderItem.orderId)
        .filter(Order.status.in_(COMPLETED_ORDER_STATUSES))
        .scalar()
        or 0
    )
    top_products_query = (
        db.query(
            OrderItem.productId,
            Product.title,
            func.sum(OrderItem.quantity).label("total_sold"),
        )
        .join(Order, Order.id == OrderItem.orderId)
        .filter(Order.status.in_(COMPLETED_ORDER_STATUSES))
        .join(Product, Product.id == OrderItem.productId)
        .group_by(OrderItem.productId, Product.title)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
        .all()
    )

    return {
        "total_orders": int(total_orders),
        "completed_orders": int(completed_orders),
        "pending_orders": int(pending_orders),
        "total_revenue": round(float(total_revenue), 2),
        "revenue_last_30_days": round(float(revenue_last_30_days), 2),
        "units_sold": int(units_sold),
        "top_products": [
            {"product_id": product_id, "title": title, "total_sold": int(total_sold)}
            for product_id, title, total_sold in top_products_query
        ],
    }


def get_daily_sales(db: Session, days: int = 30) -> dict:
    today = datetime.now(timezone.utc).date()
    start_date = today - timedelta(days=days - 1)
    start_datetime = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end_datetime = datetime.combine(today + timedelta(days=1), time.min, tzinfo=timezone.utc)

    orders = (
        db.query(Order.createdAt, Order.total)
        .filter(
            Order.status.in_(COMPLETED_ORDER_STATUSES),
            Order.createdAt >= start_datetime,
            Order.createdAt < end_datetime,
        )
        .all()
    )

    sales_by_date = {
        (start_date + timedelta(days=index)).isoformat(): {"orders": 0, "revenue": 0.0}
        for index in range(days)
    }

    for created_at, total in orders:
        if created_at is None:
            continue

        if created_at.tzinfo is not None and created_at.utcoffset() is not None:
            order_date = created_at.astimezone(timezone.utc).date()
        else:
            order_date = created_at.date()

        date_string = order_date.isoformat()
        if date_string in sales_by_date:
            sales_by_date[date_string]["orders"] += 1
            sales_by_date[date_string]["revenue"] += float(total or 0)

    daily_sales = [
        {"date": day, "orders": values["orders"], "revenue": round(values["revenue"], 2)}
        for day, values in sales_by_date.items()
    ]
    return {
        "period_days": days,
        "start_date": start_date.isoformat(),
        "end_date": today.isoformat(),
        "total_orders": sum(row["orders"] for row in daily_sales),
        "total_revenue": round(sum(row["revenue"] for row in daily_sales), 2),
        "daily_sales": daily_sales,
    }
