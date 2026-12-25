from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.db_models.user import User
from app.schemas.order import OrderCreate, OrderPublic
from app.services.checkout import create_order as place_order
from app.services.orders import get_order, order_history

router = APIRouter(prefix="/orders", tags=["Orders"])


@router.get("", response_model=list[OrderPublic])
def get_orders(
    lang: str = Query("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return order_history(db, current_user.id, lang)


@router.get("/{order_id}", response_model=OrderPublic)
def get_order_by_id(
    order_id: int,
    lang: str = Query("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return get_order(db, current_user.id, order_id, lang)


@router.post("", response_model=OrderPublic, status_code=201)
def create_order(
    order_data: OrderCreate,
    lang: str = Query("en"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, min_length=1, max_length=64),
):
    order = place_order(db, current_user.id, order_data, lang, idempotency_key)
    return get_order(db, current_user.id, order.id, lang)
