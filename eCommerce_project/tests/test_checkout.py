import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.models.order import Order


def add(client, headers, product_id, quantity=1):
    return client.post(
        "/cart/items", headers=headers, json={"product_id": product_id, "quantity": quantity}
    )


def cart_lines(client, headers):
    items = client.get("/cart", headers=headers).json()["items"]

    return [(item["product_id"], item["quantity"]) for item in items]


def count_orders(db_session):
    return db_session.scalar(select(func.count()).select_from(Order))


@pytest.fixture
def dev_routes(
    monkeypatch,
):  # monkeypatch is a built-in pytest fixture. It changes an attribute for one test and puts the old value back afterwards.
    """Turn on the development-only routes for one test."""
    monkeypatch.setattr(settings, "enable_dev_routes", True)


def test_checkout_creates_a_pending_order_and_reserves_stock(
    client, customer_headers, make_product, db_session
):
    shirt = make_product(name="Shirt", price_cents=2000, stock=5)
    mug = make_product(name="Mug", price_cents=500, stock=10)
    add(client, customer_headers, shirt.id, 2)
    add(client, customer_headers, mug.id, 3)

    response = client.post("/checkout", headers=customer_headers)

    assert response.status_code == 201
    order = response.json()
    assert order["status"] == "pending"
    assert order["total_cents"] == 2 * 2000 + 3 * 500
    assert order["paid_at"] is None
    assert [
        (item["product_id"], item["product_name"], item["unit_price_cents"], item["quantity"])
        for item in order["items"]
    ] == [(shirt.id, "Shirt", 2000, 2), (mug.id, "Mug", 500, 3)]
    db_session.refresh(shirt)
    db_session.refresh(mug)

    assert (shirt.stock, mug.stock) == (3, 7)
    # The cart is emptied by the payment, not by the checkout
    assert cart_lines(client, customer_headers) == [(shirt.id, 2), (mug.id, 3)]


def test_checkout_with_an_empty_cart_is_a_400(client, customer_headers, db_session):
    response = client.post("/checkout", headers=customer_headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "EMPTY_CART"
    assert count_orders(db_session) == 0


@pytest.mark.parametrize(
    ("field", "value"), [("stock", 1), ("is_active", False)], ids=["stock-dropped", "deactivated"]
)
def test_an_item_that_cannot_be_bought_is_a_409_and_changes_nothing(
    client, customer_headers, make_product, db_session, field, value
):
    first = make_product(stock=5)
    second = make_product(stock=5)
    add(client, customer_headers, first.id, 2)
    add(client, customer_headers, second.id, 3)
    setattr(second, field, value)  # after it went into the cart
    db_session.commit()

    response = client.post("/checkout", headers=customer_headers)

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "OUT_OF_STOCK"
    assert error["details"]["product_id"] == second.id
    # The first product was reserved before the second one failed: that must be undone too.
    db_session.refresh(first)
    assert first.stock == 5
    assert count_orders(db_session) == 0
    assert cart_lines(client, customer_headers) == [(first.id, 2), (second.id, 3)]


def test_checkout_requires_login(client):
    assert client.post("/checkout").status_code == 401


def test_paying_marks_the_order_paid_and_empties_the_cart(
    client, customer_headers, make_product, db_session, dev_routes
):
    shirt = make_product(stock=5)
    add(client, customer_headers, shirt.id, 2)
    order_id = client.post("/checkout", headers=customer_headers).json()["id"]

    response = client.post(f"/dev/orders/{order_id}/pay", headers=customer_headers)

    assert response.status_code == 200
    order = response.json()
    assert order["status"] == "paid"
    assert order["paid_at"] is not None
    assert cart_lines(client, customer_headers) == []
    db_session.refresh(shirt)
    assert shirt.stock == 3  # still reserved: paying does not touch stock


def test_paying_twice_is_a_409(client, customer_headers, make_product, dev_routes):
    shirt = make_product()
    add(client, customer_headers, shirt.id)
    order_id = client.post("/checkout", headers=customer_headers).json()["id"]

    first = client.post(f"/dev/orders/{order_id}/pay", headers=customer_headers)
    second = client.post(f"/dev/orders/{order_id}/pay", headers=customer_headers)

    assert first.status_code == 200
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "CONFLICT"


def test_nobody_can_pay_another_users_order(client, customer_headers, make_product, dev_routes):
    shirt = make_product()
    add(client, customer_headers, shirt.id)
    order_id = client.post("/checkout", headers=customer_headers).json()["id"]
    client.post("/auth/register", json={"email": "other@example.com", "password": "other-password"})
    login = client.post(
        "/auth/login", json={"email": "other@example.com", "password": "other-password"}
    )
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}

    response = client.post(f"/dev/orders/{order_id}/pay", headers=other)

    assert response.status_code == 404


def test_dev_routes_answer_like_a_missing_url_when_off(
    client, customer_headers, make_product, monkeypatch
):
    monkeypatch.setattr(settings, "enable_dev_routes", False)  # whatever .env says
    shirt = make_product()
    add(client, customer_headers, shirt.id)
    order_id = client.post("/checkout", headers=customer_headers).json()["id"]

    response = client.post(f"/dev/orders/{order_id}/pay", headers=customer_headers)

    assert response.status_code == 404
    assert response.json() == client.post("/no-such-url").json()


def test_database_refuses_an_unknown_order_status(db_session, admin):
    db_session.add(Order(user_id=admin.id, total_cents=0, status="payed"))

    with pytest.raises(IntegrityError, match="ck_orders_status_valid"):
        db_session.flush()
