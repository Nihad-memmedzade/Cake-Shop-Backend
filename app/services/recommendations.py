from sqlalchemy.orm import Session

from app.db_models.product import Product
from app.db_models.product_embedding import ProductEmbedding
from app.services.products import get_product_model_or_404, products_to_dict


def related_products(db: Session, product_id: int, limit: int, lang: str):
    current_product = get_product_model_or_404(db, product_id)

    current_embedding = (
        db.query(ProductEmbedding).filter(ProductEmbedding.product_id == product_id).first()
    )

    if current_embedding is None:
        return get_rule_based_recommendations(
            db,
            current_product,
            product_id,
            limit,
            lang,
        )

    distance = ProductEmbedding.embedding.cosine_distance(current_embedding.embedding)

    related_products = (
        db.query(Product)
        .join(
            ProductEmbedding,
            Product.id == ProductEmbedding.product_id,
        )
        .filter(
            Product.id != product_id,
            Product.quantity > 0,
            ProductEmbedding.model_version == current_embedding.model_version,
        )
        .order_by(
            distance.asc(),
            Product.id.asc(),
        )
        .limit(limit)
        .all()
    )

    return products_to_dict(related_products, lang)


def get_rule_based_recommendations(
    db: Session,
    current_product: Product,
    product_id: int,
    limit: int,
    lang: str,
):
    products = (
        db.query(Product)
        .filter(
            Product.id != product_id,
            Product.quantity > 0,
        )
        .order_by(Product.id.asc())
        .all()
    )

    def priority(product: Product):
        if product.category.casefold() == current_product.category.casefold():
            return 0
        if product.flavor.casefold() == current_product.flavor.casefold():
            return 1
        return 2

    return products_to_dict(sorted(products, key=priority)[:limit], lang)
