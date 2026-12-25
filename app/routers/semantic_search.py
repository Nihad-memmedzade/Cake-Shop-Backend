from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.constants import MODEL_NAME
from app.database import get_db
from app.schemas.catalog import SearchParams
from app.services.catalog import apply_filters
from app.services.search import semantic_matches, serialize_product

router = APIRouter(prefix="/ai-search", tags=["AI Semantic Search"])


@router.get("/")
def semantic_search(params: Annotated[SearchParams, Query()], db: Session = Depends(get_db)):
    matches = semantic_matches(db, params.q, params.limit)
    scores = {p.id: round(score, 4) for p, score in matches}
    ranked = apply_filters((p for p, _ in matches), params)
    results = [
        {**serialize_product(p, params.lang), "similarity_score": scores[p.id]} for p in ranked
    ]
    return {
        "query": params.q,
        "total_results": len(results),
        "model": MODEL_NAME,
        "results": results,
    }
