from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import get_current_admin
from app.database import get_db
from app.services.analytics import get_analytics_overview as calculate_overview
from app.services.analytics import get_daily_sales

router = APIRouter(
    prefix="/admin/analytics",
    tags=["Admin - Analytics"],
    dependencies=[Depends(get_current_admin)],
)


@router.get("/overview")
def get_analytics_overview(db: Session = Depends(get_db)):
    return calculate_overview(db)


@router.get("/sales")
def get_sales_analytics(
    days: int = Query(default=30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    return get_daily_sales(db, days)
