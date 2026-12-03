from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.order import Order, OrderItem
from app.models.user import Role, User

JAN_1 = datetime(2026, 1, 1, tzinfo=UTC)


@pytest.fixture
def customer_id(client, customer_headers):
    return client.get("/me", headers=customer_headers).json()["id"]


@pytest.fixture
def other_id(db_session):
    """Another customer. The first customer must never see their orders."""
    user = User(email="other@example.com", password_hash="not-a-real-hash")
    db_session.add(user)
    db_session.commit()

    return user.id


@pytest.fixture
def make_order(db_session, make_product):
    """A factory: each call inserts one order of one shirt. Pass only what the test cares about."""
    shirt = make_product(name="Shirt", price_cents=2000)

    def make(user_id, status="paid", **fields):
        item = OrderItem(
            product_id=shirt.id, product_name="Shirt", unit_price_cents=2000, quantity=1
        )
        order = Order(user_id=user_id, status=status, total_cents=2000, items=[item], **fields)
        db_session.add(order)
        db_session.commit()

        return order

    return make


def order_ids(response):
    return [order["id"] for order in response.json()["data"]]


def test_customers_see_only_their_own_orders_newest_first(
    client, customer_headers, customer_id, other_id, make_order
):
    # Created first but placed later: the order must come from created_at, not from the id.
    newer = make_order(customer_id, created_at=JAN_1 + timedelta(days=1))
    older = make_order(customer_id, created_at=JAN_1)
    make_order(other_id)

    response = client.get("/orders", headers=customer_headers)

    assert response.status_code == 200
    assert order_ids(response) == [newer.id, older.id]
    assert response.json()["total"] == 2
    assert response.json()["data"][0]["items"] == [
        {
            "product_id": newer.items[0].product_id,
            "product_name": "Shirt",
            "unit_price_cents": 2000,
            "quantity": 1,
        }
    ]


def test_order_history_is_paginated(client, customer_headers, customer_id, make_order):
    orders = [make_order(customer_id, created_at=JAN_1 + timedelta(days=day)) for day in range(3)]

    response = client.get("/orders?page=2&limit=1", headers=customer_headers)

    body = response.json()
    assert (body["page"], body["limit"], body["total"]) == (2, 1, 3)
    assert order_ids(response) == [orders[1].id]  # newest first: page 1 holds orders[2]


def test_another_customers_order_looks_missing(client, customer_headers, other_id, make_order):
    order = make_order(other_id)

    response = client.get(f"/orders/{order.id}", headers=customer_headers)

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    ("method", "path"), [("GET", "/admin/orders"), ("PATCH", "/admin/orders/1")]
)
def test_customers_cannot_use_admin_order_routes(client, customer_headers, method, path):
    response = client.request(method, path, headers=customer_headers, json={"status": "shipped"})

    assert response.status_code == 403


def test_admin_lists_every_customers_orders_and_filters_by_status(
    client, admin_headers, customer_id, other_id, make_order
):
    paid = make_order(customer_id, created_at=JAN_1, stripe_session_id="cs_test_paid")
    shipped = make_order(other_id, status="shipped", created_at=JAN_1 + timedelta(days=1))
    pending = make_order(customer_id, status="pending", created_at=JAN_1 + timedelta(days=2))

    everything = client.get("/admin/orders", headers=admin_headers)
    only_paid = client.get("/admin/orders?status=paid", headers=admin_headers)

    assert [(order["id"], order["user_id"]) for order in everything.json()["data"]] == [
        (pending.id, customer_id),
        (shipped.id, other_id),
        (paid.id, customer_id),
    ]
    assert [(order["id"], order["stripe_session_id"]) for order in only_paid.json()["data"]] == [
        (paid.id, "cs_test_paid")
    ]
    assert only_paid.json()["total"] == 1
    # A typo is an error, not an empty list.
    assert client.get("/admin/orders?status=shiped", headers=admin_headers).status_code == 422


def test_admin_ships_a_paid_order_and_the_customer_sees_it(
    client, admin_headers, customer_headers, customer_id, make_order
):
    order = make_order(customer_id, status="paid")

    response = client.patch(
        f"/admin/orders/{order.id}", headers=admin_headers, json={"status": "shipped"}
    )

    assert response.status_code == 200
    assert response.json()["status"] == "shipped"
    mine = client.get(f"/orders/{order.id}", headers=customer_headers)
    assert (mine.status_code, mine.json()["status"]) == (200, "shipped")


@pytest.mark.parametrize(
    ("current", "requested"),
    [("shipped", "pending"), ("pending", "shipped"), ("paid", "cancelled")],
    ids=["back-to-pending", "not-paid-yet", "cancel-a-paid-order"],
)
def test_admin_cannot_make_any_other_status_change(
    client, admin_headers, customer_id, make_order, db_session, current, requested
):
    order = make_order(customer_id, status=current)

    response = client.patch(
        f"/admin/orders/{order.id}", headers=admin_headers, json={"status": requested}
    )

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "INVALID_STATUS_TRANSITION"
    assert error["details"] == {"from": current, "to": requested}
    db_session.refresh(order)
    assert order.status == current


def test_changing_the_status_of_a_missing_order_is_a_404(client, admin_headers):
    response = client.patch(
        "/admin/orders/999999", headers=admin_headers, json={"status": "shipped"}
    )

    assert response.status_code == 404


def test_a_status_change_is_really_committed(committing_client, committing_engine):
    """
    The other tests share one session with the app, so they would pass even if the app
    forgot to commit. Here a fresh session checks what was really saved.
    """
    with Session(committing_engine) as db:
        admin = User(
            email="admin@example.com",
            password_hash=hash_password("admin-password"),
            role=Role.ADMIN,
        )
        db.add(admin)
        db.flush()  # gives admin.id
        order = Order(user_id=admin.id, status="paid", total_cents=0)  # whose order does not matter
        db.add(order)
        db.commit()
        order_id = order.id
    token = committing_client.post(
        "/auth/login", json={"email": "admin@example.com", "password": "admin-password"}
    ).json()["access_token"]

    response = committing_client.patch(
        f"/admin/orders/{order_id}",
        headers={"Authorization": f"Bearer {token}"},
        json={"status": "shipped"},
    )

    assert response.status_code == 200
    with Session(committing_engine) as db:
        assert db.get(Order, order_id).status == "shipped"
