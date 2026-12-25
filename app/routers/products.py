from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.db_models.product import Product
from app.schemas.catalog import CatalogFilters
from app.services.catalog import apply_filters
from app.services.products import (
    get_product_or_404,
    products_to_dict,
)
from app.services.recommendations import related_products

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("")
def get_products(lang: str = Query("en"), db: Session = Depends(get_db)):
    products = db.query(Product).order_by(Product.id.asc()).all()
    return products_to_dict(products, lang)


@router.get("/filter")
def filter_products(params: Annotated[CatalogFilters, Query()], db: Session = Depends(get_db)):
    products = db.query(Product).order_by(Product.id).all()
    return products_to_dict(apply_filters(products, params), params.lang)


@router.get("/new-arrivals")
def get_new_arrivals_products(lang: str = Query("en"), db: Session = Depends(get_db)):
    products = (
        db.query(Product).filter(Product.isNewArrival.is_(True)).order_by(Product.id.asc()).all()
    )
    return products_to_dict(products, lang)


@router.get("/top-rated")
def get_top_rated_products(lang: str = Query("en"), db: Session = Depends(get_db)):
    products = (
        db.query(Product).filter(Product.isTopRated.is_(True)).order_by(Product.rating.desc()).all()
    )
    return products_to_dict(products, lang)


@router.get("/best-seller")
def get_best_seller_products(lang: str = Query("en"), db: Session = Depends(get_db)):
    products = (
        db.query(Product).filter(Product.isBestSeller.is_(True)).order_by(Product.id.asc()).all()
    )
    return products_to_dict(products, lang)


@router.get("/limited-edition")
def get_limited_edition_products(
    lang: str = Query("en"),
    db: Session = Depends(get_db),
):
    products = (
        db.query(Product)
        .filter(Product.isLimitedEdition.is_(True))
        .order_by(Product.id.asc())
        .all()
    )
    return products_to_dict(products, lang)


@router.get("/search")
def search_products(
    q: Optional[str] = Query(None),
    lang: str = Query("en"),
    db: Session = Depends(get_db),
):
    query = db.query(Product)

    if q:
        keyword = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Product.title.ilike(keyword),
                Product.titleAz.ilike(keyword),
                Product.titlePl.ilike(keyword),
                Product.category.ilike(keyword),
                Product.categoryAz.ilike(keyword),
                Product.categoryPl.ilike(keyword),
                Product.flavor.ilike(keyword),
                Product.flavorAz.ilike(keyword),
                Product.flavorPl.ilike(keyword),
            )
        )

    products = query.order_by(Product.id.asc()).all()
    return products_to_dict(products, lang)


@router.get("/{product_id}/related")
def get_related_products(
    product_id: int,
    limit: int = Query(8, ge=1, le=20),
    lang: str = Query("en"),
    db: Session = Depends(get_db),
):
    return related_products(db, product_id, limit, lang)


@router.get("/{product_id}")
def get_product_by_id(
    product_id: int,
    lang: str = Query("en"),
    db: Session = Depends(get_db),
):
    return get_product_or_404(db, product_id, lang)
