import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.schemas.catalog import HybridParams
from app.services.catalog import apply_filters
from app.services.inventory import check_stock, validate_product_size
from app.services.search import hybrid_candidates
from app.services.search_utils import extract_keywords
from scripts.catalog import DEMO, check_catalog


def test_catalog_is_complete():
    rows = json.loads(DEMO.read_text(encoding="utf-8"))
    check_catalog(rows)
    rows[10]["title"] = "Wrong title"
    with pytest.raises(ValueError):
        check_catalog(rows)


@pytest.mark.parametrize("sizes", [["Medium", "Large"], [{"id": 2, "label": "Medium"}]])
def test_size_normalization(sizes):
    assert validate_product_size({"sizes": sizes}, " medium ") == "Medium"
    for size in (None, " ", "wrong"):
        with pytest.raises(HTTPException) as error:
            validate_product_size({"sizes": sizes}, size)
        assert error.value.status_code == 422
    assert validate_product_size({"sizes": []}, None) is None


def test_stock_boundary():
    product = SimpleNamespace(id=1, quantity=2)
    check_stock(product, 2)
    for count, status in [(0, 422), (3, 409)]:
        with pytest.raises(HTTPException) as error:
            check_stock(product, count)
        assert error.value.status_code == status


def test_filtered_rankings_and_discounted_price():
    rows = [SimpleNamespace(**p) for p in json.loads(DEMO.read_text(encoding="utf-8"))]
    ranks = [rows[15], rows[0], rows[1]]
    assert apply_filters(ranks, HybridParams(q="cake")) == ranks
    params = HybridParams(q="cake", sort="priceLow", sizes=["Medium"], maxPrice=45)
    assert [p.id for p in apply_filters(ranks, params)] == [1, 2]
    assert [p.id for p in apply_filters(ranks, HybridParams(q="cake", flavors=["Chocolate"]))] == [
        1
    ]


def test_short_and_blank_queries():
    for q in ["x", "  ", "a" * 301]:
        with pytest.raises(ValueError):
            HybridParams(q=q)
    assert HybridParams(q="  cake   shop   ").q == "cake shop"


def test_relevance_window():
    assert hybrid_candidates([(1, 0.9), (2, 0.72), (3, 0.69)]) == [1, 2]
    assert hybrid_candidates([(1, 0.4)]) == []


def test_aliases():
    assert extract_keywords("veqan oreolu tort") == ["vegan", "oreo"]
    assert extract_keywords("wegańskie karmelowe") == ["vegan", "karmel"]
