from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_admin
from app.database import get_db
from app.db_models.product import Product
from app.services.dynamic_pricing import calculate_dynamic_price, pricing_suggestions

router = APIRouter(
    prefix="/admin/dynamic-pricing",
    tags=["Admin - Dynamic Pricing"],
    dependencies=[Depends(get_current_admin)],
)


@router.get("/products")
def get_all_pricing_suggestions(db: Session = Depends(get_db)):
    products = db.query(Product).order_by(Product.id.asc()).all()
    return pricing_suggestions(db, products)


@router.get("/products/{product_id}")
def get_product_pricing_suggestion(product_id: int, db: Session = Depends(get_db)):
    product = db.query(Product).filter(Product.id == product_id).first()
    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")
    return calculate_dynamic_price(db, product)
