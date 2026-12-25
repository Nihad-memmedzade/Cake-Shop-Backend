from app.database import engine
from app.db_models.product_embedding import ProductEmbedding


def create_embedding_table():
    ProductEmbedding.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    print("Product embeddings table is ready!")


if __name__ == "__main__":
    create_embedding_table()
