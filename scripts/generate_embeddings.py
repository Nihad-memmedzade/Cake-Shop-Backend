from datetime import datetime, timezone

from app.core.constants import MODEL_NAME
from app.database import SessionLocal
from app.db_models.product import Product
from app.db_models.product_embedding import ProductEmbedding
from app.services.embedding_model import get_ai_model


def build_product_text(product: Product) -> str:

    fields = [
        product.title,
        product.titleAz,
        product.titlePl,
        product.category,
        product.categoryAz,
        product.categoryPl,
        product.flavor,
        product.flavorAz,
        product.flavorPl,
        product.description,
        product.descriptionAz,
        product.descriptionPl,
    ]

    if product.tags:
        if isinstance(product.tags, (list, tuple)):
            fields.extend(str(tag) for tag in product.tags if tag is not None)

        elif isinstance(product.tags, str):
            fields.append(product.tags)

    cleaned_fields = [
        str(field).strip() for field in fields if field is not None and str(field).strip()
    ]

    product_text = " | ".join(cleaned_fields)

    return product_text


def generate_embeddings() -> None:
    model = get_ai_model()
    with SessionLocal.begin() as db:
        products = db.query(Product).order_by(Product.id).all()
        if not products:
            raise SystemExit("No products found. Import a catalog first.")
        texts = [build_product_text(p) for p in products]
        lengths = [len(model.tokenizer.encode(text, truncation=False)) for text in texts]
        if max(lengths) > model.max_seq_length:
            raise ValueError(
                f"Longest input has {max(lengths)} tokens, model allows {model.max_seq_length}. Shorten the descriptions."
            )
        embeddings = model.encode(texts, normalize_embeddings=True)
        for product, vector in zip(products, embeddings, strict=True):
            db.merge(
                ProductEmbedding(
                    product_id=product.id,
                    embedding=vector.tolist(),
                    model_version=MODEL_NAME,
                    updated_at=datetime.now(timezone.utc),
                )
            )
    print(f"Saved {len(texts)} embeddings. Token range {min(lengths)} to {max(lengths)}.")


if __name__ == "__main__":
    generate_embeddings()
