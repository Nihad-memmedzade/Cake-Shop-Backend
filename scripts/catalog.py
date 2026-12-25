import json
from pathlib import Path

from sqlalchemy import select

from app.core.config import BASE_DIR
from app.core.constants import MODEL_NAME
from app.db_models import Product, ProductEmbedding

DEMO = BASE_DIR / "database" / "demo_catalog.json"
REFERENCE = BASE_DIR / "evaluation" / "ground_truth.json"
TRANSLATIONS = [
    f"{field}{lang}"
    for lang in ("Az", "Pl")
    for field in ("title", "category", "description", "flavor")
]


def catalog_rows(db):
    columns = list(Product.__table__.columns)
    return [dict(row) for row in db.execute(select(*columns).order_by(Product.id)).mappings()]


def check_catalog(rows, reference=REFERENCE):
    expected = json.loads(Path(reference).read_text(encoding="utf-8"))["product_lookup"]
    by_id = {str(row["id"]): row for row in rows}
    if len(by_id) != len(rows) or by_id.keys() != expected.keys():
        raise ValueError("Product IDs do not match the evaluation catalog.")
    for key, title in expected.items():
        row = by_id[key]
        if row["title"] != title:
            raise ValueError(f"Product {key} has a different title from the evaluation catalog.")
        if any(not (row.get(field) or "").strip() for field in TRANSLATIONS):
            raise ValueError(f"Product {key} has missing translations.")


def check_evaluation(db, reference=REFERENCE):
    rows = catalog_rows(db)
    check_catalog(rows, reference)
    indexed = set(
        db.scalars(
            select(ProductEmbedding.product_id).where(ProductEmbedding.model_version == MODEL_NAME)
        )
    )
    if any(row["id"] not in indexed or row["quantity"] < 1 for row in rows):
        raise ValueError(
            "All evaluation products must be in stock and have current model embeddings."
        )


def export_catalog(target: Path):
    from app.database import SessionLocal

    with SessionLocal() as db:
        rows = catalog_rows(db)
    with target.open("x", encoding="utf-8") as file:
        json.dump(rows, file, ensure_ascii=False, indent=2)
    print(f"Exported {len(rows)} catalog entries.")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--export", type=Path, required=True)
    export_catalog(parser.parse_args().export)
