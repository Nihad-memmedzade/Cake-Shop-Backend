import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.db_models import CartItem, Order, Product, User
from main import app
from scripts.catalog import DEMO

TEST_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not TEST_URL, reason="Set TEST_DATABASE_URL to use an isolated PostgreSQL schema"
)


@pytest.fixture
def database():
    schema = "cake_test_" + secrets.token_hex(8)
    engine = create_engine(TEST_URL)
    with engine.begin() as conn:
        conn.execute(text(f'CREATE SCHEMA "{schema}"'))
    scoped = engine.execution_options(schema_translate_map={None: schema})
    factory = sessionmaker(scoped)
    try:
        Base.metadata.create_all(scoped)
        with factory.begin() as db:
            db.add_all(Product(**row) for row in json.loads(DEMO.read_text(encoding="utf-8")))

        def override():
            with factory() as db:
                yield db

        app.dependency_overrides[get_db] = override
        yield factory
    finally:
        app.dependency_overrides.pop(get_db, None)
        with engine.begin() as conn:
            conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


def customer():
    client = TestClient(app)
    result = client.post(
        "/auth/register",
        json={
            "fullName": "Test Customer",
            "email": secrets.token_hex(8) + "@example.test",
            "password": secrets.token_urlsafe(24),
        },
    )
    assert result.status_code == 201
    client.headers["Authorization"] = "Bearer " + result.json()["accessToken"]
    return client


def line(qty=1, size="Medium"):
    return {"productId": 1, "quantity": qty, "size": size}


def payload(*items):
    return {
        "paymentMethod": "cash",
        "items": list(items),
        "billingDetails": {
            "firstName": "Test",
            "lastName": "User",
            "country": "Poland",
            "city": "Warsaw",
            "streetAddress": "Example road",
            "postcode": "00000",
            "phone": "0000000",
            "email": "test@example.test",
        },
    }


def test_cart_and_checkout_consistency(database):
    client = customer()
    assert client.post("/cart", json=line(size="wrong")).status_code == 422
    assert client.post("/cart", json=line(3, " medium ")).json()["selectedSize"] == "Medium"
    assert client.post("/cart", json=line(3, "Large")).status_code == 409
    assert client.post("/cart", json=line(2, "Large")).status_code == 201
    assert client.put("/cart/1", json=line(4)).status_code == 409
    for data, status in [
        (payload(line(1, "wrong")), 422),
        (payload(line(3), line(3, "Large")), 409),
        (payload(line(6)), 409),
        (payload(line(1, None)), 422),
    ]:
        assert client.post("/orders", json=data).status_code == status
    assert len(client.get("/cart").json()) == 2
    assert client.get("/orders").json() == []
    assert client.get("/products/1").json()["quantity"] == 5
    header = {"Idempotency-Key": secrets.token_hex(16)}
    result = client.post("/orders", json=payload(line()), headers=header)
    assert result.status_code == 201 and result.json()["total"] == 40.95
    assert (
        client.post("/orders", json=payload(line()), headers=header).json()["id"]
        == result.json()["id"]
    )
    assert client.post("/orders", json=payload(line(2)), headers=header).status_code == 409
    assert client.get("/products/1").json()["quantity"] == 4
    assert sum(i["quantity"] for i in client.get("/cart").json()) == 4
    other = customer()
    assert other.get("/cart").json() == []
    assert other.get("/orders/" + str(result.json()["id"])).status_code == 404
    assert other.get("/admin/analytics/overview").status_code == 403


def test_concurrent_orders(database):
    with database.begin() as db:
        db.get(Product, 1).quantity = 1
    customers = [customer(), customer()]
    barrier = Barrier(2)

    def buy(client):
        barrier.wait(timeout=10)
        return client.post("/orders", json=payload(line())).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(buy, customers)) == [201, 409]
    with database() as db:
        assert db.get(Product, 1).quantity == 0
        assert db.query(Order).count() == 1


def test_legacy_cart_and_admin(database):
    client = customer()
    with database.begin() as db:
        user = db.query(User).one()
        db.add(CartItem(userId=user.id, productId=1, size="legacy", quantity=1))
        user.role = "admin"
    assert client.delete("/cart/1?size=legacy").status_code == 200
    assert client.post("/cart", json=line()).status_code == 201
    data = payload()
    del data["items"]
    assert client.post("/orders", json=data).status_code == 201
    assert client.get("/admin/analytics/overview").json()["total_revenue"] == 0
    with database.begin() as db:
        db.query(Order).one().status = "completed"
    assert client.get("/admin/analytics/overview").json()["total_revenue"] == 40.95
    assert client.get("/admin/dynamic-pricing/products").json()[0]["sold_last_30_days"] == 1


def test_search_contracts(database, monkeypatch):
    from app.routers import hybrid_search as hybrid
    from app.routers import semantic_search as semantic

    def products(db):
        return [db.get(Product, pid) for pid in [16, 1, 2]]

    monkeypatch.setattr(hybrid, "rank", lambda db, q, limit: products(db)[:limit])
    monkeypatch.setattr(
        semantic, "semantic_matches", lambda db, q, limit: [(p, 0.8) for p in products(db)[:limit]]
    )
    client = TestClient(app)
    for path in ["/ai-search/", "/hybrid-search/"]:
        assert client.get(path, params={"q": " x "}).status_code == 422
        response = client.get(
            path,
            params={
                "q": "cake",
                "sort": "priceLow",
                "sizes": "Medium",
                "lang": "az",
                "maxPrice": 45,
            },
        )
        assert response.status_code == 200
        items = response.json()
        if path == "/ai-search/":
            assert items["total_results"] == 2
            items = items["results"]
        assert [p["id"] for p in items] == [1, 2]
        assert items[0]["title"] == items[0]["titleAz"]


def test_localized_wishlist_and_order_history(database):
    client = customer()
    for _ in range(2):
        assert client.post("/wishlist/1").status_code == 201
    saved = client.get("/wishlist?lang=pl").json()
    assert len(saved) == 1 and saved[0]["stock"] == 5
    assert client.delete("/wishlist/1").status_code == 200
    assert client.get("/wishlist").json() == []
    result = client.post("/orders", json=payload(line(), line(size="Large")))
    assert result.status_code == 201
    orders = client.get("/orders?lang=pl").json()
    assert len(orders) == 1 and len(orders[0]["items"]) == 2
    assert all(item["title"] == saved[0]["title"] for item in orders[0]["items"])
    assert orders[0]["total"] == 81.9


def test_checkout_optional_fields_and_validation(database):
    client = customer()
    data = payload(line())
    details = data["billingDetails"]
    details["email"] = "a@@b.co"
    assert client.post("/orders", json=data).status_code == 422
    assert client.get("/products/1").json()["stock"] == 5
    details.update(
        email="valid@example.test",
        companyName="Cake House",
        apartment="12A",
        province="Mazowieckie",
    )
    response = client.post("/orders", json=data)
    assert response.status_code == 201
    saved = client.get("/orders/" + str(response.json()["id"])).json()
    assert all(saved[key] == value for key, value in details.items())
