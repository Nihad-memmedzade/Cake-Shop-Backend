from types import SimpleNamespace

from app.services.search_utils import (
    escape_like,
    extract_keywords,
    normalize_query,
    reciprocal_rank_fusion,
)


def product(product_id: int):
    return SimpleNamespace(id=product_id)


def test_query_normalization():
    assert normalize_query("  chocolate    birthday  cake  ") == "chocolate birthday cake"


def test_english_keywords():
    assert extract_keywords("I want a chocolate birthday cake") == ["chocolate", "birthday"]


def test_azerbaijani_keywords():
    assert extract_keywords("mən şokoladlı tort istəyirəm") == ["şokoladlı"]


def test_polish_keywords():
    assert extract_keywords("chcę tort czekoladowy") == ["czekoladowy"]


def test_like_escaping():
    assert escape_like("100%_foo\\") == "100\\%\\_foo\\\\"


def test_rrf_both_lists_affect_rank():
    products = {i: product(i) for i in range(1, 5)}
    ranked = reciprocal_rank_fusion(
        [products[1], products[2], products[3]],
        [products[2], products[3], products[4]],
        limit=4,
    )
    assert [p.id for p in ranked] == [2, 3, 1, 4]


def test_rrf_limit_and_no_duplicates():
    products = [product(i) for i in range(1, 6)]
    result = reciprocal_rank_fusion(products, products, limit=3)
    assert len(result) == 3
    assert len({p.id for p in result}) == 3


def test_rrf_allowed_ids():
    products = [product(i) for i in range(1, 5)]
    result = reciprocal_rank_fusion(products, list(reversed(products)), 4, allowed_ids={2, 3})
    assert {p.id for p in result} == {2, 3}


def test_rrf_empty_inputs():
    assert reciprocal_rank_fusion([], [], 5) == []
