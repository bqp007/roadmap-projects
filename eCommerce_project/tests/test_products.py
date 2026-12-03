import pytest
from sqlalchemy.exc import IntegrityError

from app.models.category import Category
from app.models.product import Product
from scripts.seed import CATEGORIES, PRODUCTS, seed


def test_list_shows_only_active_products(client, make_product):
    make_product(name="Visible")
    make_product(name="Hidden", is_active=False)

    response = client.get("/products")

    assert response.status_code == 200
    body = response.json()
    assert [product["name"] for product in body["data"]] == ["Visible"]
    assert (body["page"], body["limit"], body["total"]) == (1, 20, 1)


def test_get_product_returns_price_in_cents(client, make_product, category):
    product = make_product(name="Tee", price_cents=1999, category_id=category.id)

    response = client.get(f"/products/{product.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["price_cents"] == 1999
    assert body["currency"] == "usd"
    assert body["category_id"] == category.id


def test_inactive_product_looks_exactly_like_a_missing_one(client, make_product):
    hidden = make_product(is_active=False)

    inactive = client.get(f"/products/{hidden.id}")
    missing = client.get("/products/999999")

    assert inactive.status_code == missing.status_code == 404
    assert inactive.json()["error"]["code"] == "NOT_FOUND"


def test_id_too_big_for_the_database_is_a_422_not_a_500(client):
    response = client.get("/products/99999999999")

    assert response.status_code == 422


def test_categories_are_listed_by_name(client, db_session):
    db_session.add_all(
        [Category(name="Women", slug="women"), Category(name="Accessories", slug="accessories")]
    )
    db_session.commit()

    response = client.get("/categories")

    assert response.status_code == 200
    assert [category["slug"] for category in response.json()] == ["accessories", "women"]


def test_database_refuses_negative_stock(db_session):
    db_session.add(Product(name="Broken", price_cents=100, stock=-1))

    with pytest.raises(IntegrityError, match="ck_products_stock_non_negative"):
        db_session.flush()


def test_seed_can_run_twice(db_session):
    first = seed(db_session)
    second = seed(db_session)

    assert first == (len(CATEGORIES), len(PRODUCTS))
    assert second == (0, 0)
