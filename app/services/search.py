from sqlalchemy import Text, and_, case, cast, or_
from sqlalchemy.orm import Session

from app.core.constants import MODEL_NAME
from app.db_models.product import Product
from app.db_models.product_embedding import ProductEmbedding
from app.services.embedding_model import get_ai_model
from app.services.products import product_to_dict
from app.services.search_utils import (
    escape_like,
    extract_keywords,
    reciprocal_rank_fusion,
)

CANDIDATE_LIMIT = 30

MIN_SEMANTIC_SIMILARITY = 0.50
SEMANTIC_SCORE_WINDOW = 0.20
MAX_SEMANTIC_RESULTS = 10


def keyword_search(
    db: Session,
    query: str,
) -> list[Product]:

    keywords = extract_keywords(query)

    if not keywords:
        return []

    searchable_columns = [
        Product.title,
        Product.titleAz,
        Product.titlePl,
        Product.category,
        Product.categoryAz,
        Product.categoryPl,
        Product.flavor,
        Product.flavorAz,
        Product.flavorPl,
        Product.description,
        Product.descriptionAz,
        Product.descriptionPl,
    ]

    title_columns = [
        Product.title,
        Product.titleAz,
        Product.titlePl,
    ]

    flavor_columns = [
        Product.flavor,
        Product.flavorAz,
        Product.flavorPl,
    ]

    conditions = []
    score_parts = []

    for word in keywords:
        pattern = f"%{escape_like(word)}%"

        word_condition = or_(
            *(column.ilike(pattern, escape="\\") for column in searchable_columns),
            cast(Product.tags, Text).ilike(
                pattern,
                escape="\\",
            ),
        )

        title_match = or_(*(column.ilike(pattern, escape="\\") for column in title_columns))

        flavor_match = or_(*(column.ilike(pattern, escape="\\") for column in flavor_columns))

        conditions.append(word_condition)

        score_parts.extend(
            [
                case(
                    (title_match, 5),
                    else_=0,
                ),
                case(
                    (flavor_match, 3),
                    else_=0,
                ),
                case(
                    (word_condition, 1),
                    else_=0,
                ),
            ]
        )

    relevance_score = sum(score_parts)

    products = (
        db.query(Product)
        .filter(
            Product.quantity > 0,
            and_(*conditions),
        )
        .order_by(
            relevance_score.desc(),
            Product.id.asc(),
        )
        .limit(CANDIDATE_LIMIT)
        .all()
    )

    return products


def semantic_matches(
    db: Session, query: str, limit: int = MAX_SEMANTIC_RESULTS
) -> list[tuple[Product, float]]:
    model = get_ai_model()

    query_vector = model.encode(
        query,
        normalize_embeddings=True,
    ).tolist()

    distance = ProductEmbedding.embedding.cosine_distance(query_vector)

    results = (
        db.query(
            Product,
            distance.label("distance"),
        )
        .join(
            ProductEmbedding,
            Product.id == ProductEmbedding.product_id,
        )
        .filter(
            Product.quantity > 0,
            ProductEmbedding.model_version == MODEL_NAME,
        )
        .order_by(
            distance.asc(),
            Product.id.asc(),
        )
        .limit(max(CANDIDATE_LIMIT, limit))
        .all()
    )

    return [(product, 1 - float(distance)) for product, distance in results[:limit]]


def semantic_search(db: Session, query: str) -> list[Product]:
    return [product for product, _ in semantic_matches(db, query)]


def hybrid_candidates(matches: list[tuple[Product, float]]) -> list[Product]:
    if not matches:
        return []
    threshold = max(MIN_SEMANTIC_SIMILARITY, matches[0][1] - SEMANTIC_SCORE_WINDOW)
    return [p for p, score in matches if score >= threshold][:MAX_SEMANTIC_RESULTS]


def hybrid_search(db: Session, query: str, limit: int) -> list[Product]:
    keywords = keyword_search(db, query)
    semantic = hybrid_candidates(semantic_matches(db, query, CANDIDATE_LIMIT))
    return reciprocal_rank_fusion(keywords, semantic, limit)


def serialize_product(product: Product, lang: str = "en") -> dict:
    return {
        **{c.key: getattr(product, c.key) for c in Product.__table__.columns},
        **product_to_dict(product, lang),
    }
