import time

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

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


def test_checkout_creates_a_pending_order_and_returns_the_payment_page(
    client, customer_headers, make_product, db_session
):
    shirt = make_product(name="Shirt", price_cents=2000, stock=5)
    mug = make_product(name="Mug", price_cents=500, stock=10)
    add(client, customer_headers, shirt.id, 2)
    add(client, customer_headers, mug.id, 3)

    response = client.post("/checkout", headers=customer_headers)

    assert response.status_code == 201
    body = response.json()
    assert body["checkout_url"] == "https://checkout.stripe.com/c/pay/cs_test_1"
    order = db_session.get(Order, body["order_id"])
    assert order.status == "pending"
    assert order.stripe_session_id == "cs_test_1"
    assert order.total_cents == 2 * 2000 + 3 * 500
    assert order.paid_at is None
    assert [
        (item.product_id, item.product_name, item.unit_price_cents, item.quantity)
        for item in order.items
    ] == [(shirt.id, "Shirt", 2000, 2), (mug.id, "Mug", 500, 3)]
    db_session.refresh(shirt)
    db_session.refresh(mug)
    assert (shirt.stock, mug.stock) == (3, 7)
    # The cart is emptied by the paid webhook, not by the checkout.
    assert cart_lines(client, customer_headers) == [(shirt.id, 2), (mug.id, 3)]


def test_stripe_gets_the_order_prices_the_order_id_and_an_expiry(
    client, customer_headers, make_product, fake_stripe
):
    shirt = make_product(name="Shirt", price_cents=2000)
    add(client, customer_headers, shirt.id, 2)

    order_id = client.post("/checkout", headers=customer_headers).json()["order_id"]

    [params] = fake_stripe.sessions
    assert params["line_items"] == [
        {
            "price_data": {
                "currency": "usd",
                "unit_amount": 2000,
                "product_data": {"name": "Shirt"},
            },
            "quantity": 2,
        }
    ]
    assert params["metadata"] == {"order_id": str(order_id)}  # how the webhook finds the order
    # An unpaid session expires about 30 minutes later, and its stock comes back.
    assert 30 * 60 < params["expires_at"] - time.time() <= 31 * 60


def test_when_stripe_fails_the_order_is_cancelled_and_its_stock_comes_back(
    client, customer_headers, make_product, db_session, fake_stripe
):
    shirt = make_product(stock=5)
    add(client, customer_headers, shirt.id, 2)
    fake_stripe.down = True

    response = client.post("/checkout", headers=customer_headers)

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "PAYMENT_PROVIDER_ERROR"
    assert db_session.scalars(select(Order.status)).all() == ["cancelled"]
    db_session.refresh(shirt)
    assert shirt.stock == 5
    assert cart_lines(client, customer_headers) == [(shirt.id, 2)]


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


def test_database_refuses_an_unknown_order_status(db_session, admin):
    db_session.add(Order(user_id=admin.id, total_cents=0, status="payed"))

    with pytest.raises(IntegrityError, match="ck_orders_status_valid"):
        db_session.flush()
