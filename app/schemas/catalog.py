from typing import Literal

from pydantic import BaseModel, Field, field_validator

from app.services.search_utils import normalize_query


class CatalogFilters(BaseModel):
    category: str | None = None
    flavors: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    sizes: list[str] = Field(default_factory=list)
    minPrice: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    maxPrice: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    sort: Literal["priceLow", "priceHigh", "ratingHigh", "newest", "bestSeller", "default"] = (
        "default"
    )
    lang: str = "en"


class SearchParams(CatalogFilters):
    q: str = Field(min_length=2, max_length=300)
    limit: int = Field(default=10, ge=1, le=50)

    @field_validator("q", mode="before")
    @classmethod
    def clean_query(cls, value):
        return normalize_query(value) if isinstance(value, str) else value


class HybridParams(SearchParams):
    limit: int = Field(default=6, ge=1, le=12)
