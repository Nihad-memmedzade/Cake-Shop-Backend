import argparse
import json
from pathlib import Path

from sqlalchemy import select, text

from app.database import Base, SessionLocal, engine
from app.db_models import Product
from scripts.catalog import DEMO, check_catalog


def seed_products(source: Path = DEMO):
    rows = json.loads(source.read_text(encoding="utf-8-sig"))
    check_catalog(rows)
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as db:
        db.execute(text("LOCK TABLE products IN SHARE ROW EXCLUSIVE MODE"))
        if db.scalar(select(Product.id).limit(1)) is not None:
            raise SystemExit("Catalog is not empty. No products changed.")
        db.add_all(Product(**row) for row in rows)
        db.flush()
        db.execute(
            text("SELECT setval(pg_get_serial_sequence('products','id'),max(id)) FROM products")
        )
    print(f"Imported {len(rows)} products into an empty catalog.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEMO)
    seed_products(parser.parse_args().source)
