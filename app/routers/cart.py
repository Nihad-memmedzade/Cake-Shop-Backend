from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.database import get_db
from app.db_models.user import User
from app.schemas.cart import CartActionResponse, CartItemCreate, CartItemUpdate
from app.services import cart

router = APIRouter(prefix="/cart", tags=["Cart"])
Customer = Annotated[User, Depends(get_current_user)]
Database = Annotated[Session, Depends(get_db)]


@router.get("")
def get_cart(current_user: Customer, db: Database, lang: str = "en"):
    return cart.list_items(db, current_user.id, lang)


@router.post("", status_code=201)
def add_to_cart(cart_data: CartItemCreate, current_user: Customer, db: Database, lang: str = "en"):
    return cart.write_item(
        db,
        current_user.id,
        cart_data.productId,
        cart_data.size,
        cart_data.quantity,
        lang,
        increment=True,
    )


@router.put("/{product_id}")
def update_cart_item(
    product_id: int,
    cart_data: CartItemUpdate,
    current_user: Customer,
    db: Database,
    lang: str = "en",
):
    return cart.write_item(
        db, current_user.id, product_id, cart_data.size, cart_data.quantity, lang, increment=False
    )


@router.delete("/{product_id}", response_model=CartActionResponse)
def remove_from_cart(
    product_id: int, current_user: Customer, db: Database, size: str | None = None
):
    cart.delete_items(db, current_user.id, product_id, size)
    return {"message": "Product removed from cart", "productId": product_id}


@router.delete("", response_model=CartActionResponse)
def clear_cart(current_user: Customer, db: Database):
    cart.delete_items(db, current_user.id)
    return {"message": "Cart cleared", "productId": None}
