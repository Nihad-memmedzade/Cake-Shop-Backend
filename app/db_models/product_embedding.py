from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import relationship

from app.core.constants import MODEL_NAME
from app.database import Base


class ProductEmbedding(Base):
    __tablename__ = "product_embeddings"

    product_id = Column(
        Integer,
        ForeignKey("products.id", ondelete="CASCADE"),
        primary_key=True,
    )

    embedding = Column(
        Vector(384),
        nullable=False,
    )

    model_version = Column(
        String(200),
        nullable=False,
        default=MODEL_NAME,
    )

    updated_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    product = relationship("Product")
