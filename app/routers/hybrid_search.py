from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.catalog import HybridParams
from app.services.catalog import apply_filters
from app.services.search import hybrid_search as rank
from app.services.search import serialize_product

router = APIRouter(prefix="/hybrid-search", tags=["Hybrid AI Search"])


@router.get("/")
def hybrid_search(params: Annotated[HybridParams, Query()], db: Session = Depends(get_db)):
    products = apply_filters(rank(db, params.q, params.limit), params)
    return [serialize_product(product, params.lang) for product in products]
