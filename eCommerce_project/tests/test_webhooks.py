import hashlib
import hmac
import json
import time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.main import app
from app.models.cart import CartItem
from app.models.order import Order
from app.models.product import Product
from app.models.webhook_event import ProcessedWebhookEvent

SECRET = settings.stripe_webhook_secret.get_secret_value()


def event_body(event_type, session, event_id="evt_1"):
    event = {"id": event_id, "object": "event", "type": event_type, "data": {"object": session}}
    # Stripe sends indented JSON. A route that parsed it and turned it back into bytes
    # would get different bytes, and the signature check would fail these tests.
    return json.dumps(event, indent=2).encode()


def sign(body, secret=SECRET):
    """Sign like Stripe: HMAC-SHA256 of "<timestamp>.<body>", keyed with the webhook secret."""
    timestamp = int(time.time())
    digest = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256)

    return f"t={timestamp},v1={digest.hexdigest()}"


def send(client, event_type, session, event_id="evt_1"):
    body = event_body(event_type, session, event_id)

    return client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sign(body)})


def session_for(order, payment_status="paid"):
    """The Checkout Session object of an event, as our checkout created it."""
    return {
        "id": order.stripe_session_id,
        "object": "checkout.session",
        "metadata": {"order_id": str(order.id)},
        "payment_status": payment_status,
    }


def cart_lines(client, headers):
    items = client.get("/cart", headers=headers).json()["items"]

    return [(item["product_id"], item["quantity"]) for item in items]


@pytest.fixture
def shirt(make_product):
    return make_product(stock=5)


@pytest.fixture
def order(client, customer_headers, shirt, db_session):
    """A pending order from a real checkout: 2 shirts reserved, still in the cart."""
    client.post(
        "/cart/items", headers=customer_headers, json={"product_id": shirt.id, "quantity": 2}
    )
    order_id = client.post("/checkout", headers=customer_headers).json()["order_id"]

    return db_session.get(Order, order_id)


def test_a_paid_session_marks_the_order_paid_and_empties_the_cart(
    client, customer_headers, order, shirt, db_session
):
    response = send(client, "checkout.session.completed", session_for(order))

    assert response.status_code == 200
    db_session.refresh(order)
    assert order.status == "paid"
    assert order.paid_at is not None
    assert cart_lines(client, customer_headers) == []
    db_session.refresh(shirt)
    assert shirt.stock == 3  # sold: the reserved stock stays taken


def test_an_expired_session_cancels_the_order_and_gives_the_stock_back(
    client, customer_headers, order, shirt, db_session
):
    response = send(client, "checkout.session.expired", session_for(order))

    assert response.status_code == 200
    db_session.refresh(order)
    assert order.status == "cancelled"
    db_session.refresh(shirt)
    assert shirt.stock == 5
    assert cart_lines(client, customer_headers) == [(shirt.id, 2)]  # the cart is kept


@pytest.mark.parametrize(
    ("first", "then", "status", "stock"),
    [
        ("checkout.session.completed", "checkout.session.expired", "paid", 3),
        ("checkout.session.expired", "checkout.session.completed", "cancelled", 5),
    ],
    ids=["paid-then-expired", "cancelled-then-paid"],
)
def test_once_an_order_is_paid_or_cancelled_later_events_change_nothing(
    client, order, shirt, db_session, first, then, status, stock
):
    send(client, first, session_for(order), event_id="evt_1")

    send(client, then, session_for(order), event_id="evt_2")

    db_session.refresh(order)
    db_session.refresh(shirt)
    assert (order.status, shirt.stock) == (status, stock)


def test_a_replayed_event_is_recorded_once_and_changes_nothing(
    client, customer_headers, order, shirt, db_session
):
    send(client, "checkout.session.completed", session_for(order), event_id="evt_paid")
    client.post("/cart/items", headers=customer_headers, json={"product_id": shirt.id})

    replay = send(client, "checkout.session.completed", session_for(order), event_id="evt_paid")

    assert replay.status_code == 200
    assert cart_lines(client, customer_headers) == [(shirt.id, 1)]  # the new cart is not emptied
    assert db_session.scalars(select(ProcessedWebhookEvent.stripe_event_id)).all() == ["evt_paid"]


@pytest.mark.parametrize("problem", ["missing", "wrong-secret", "other-body"])
def test_requests_not_signed_by_stripe_are_refused(client, order, db_session, problem):
    body = event_body("checkout.session.completed", session_for(order))
    signature = {
        "missing": None,
        "wrong-secret": sign(body, secret="whsec_someone_else"),
        "other-body": sign(b"other bytes"),  # our secret, but signed for different bytes
    }[problem]
    headers = {} if signature is None else {"Stripe-Signature": signature}

    response = client.post("/webhooks/stripe", content=body, headers=headers)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_SIGNATURE"
    db_session.refresh(order)
    assert order.status == "pending"


@pytest.mark.parametrize(
    ("event_type", "change"),
    [
        ("payment_intent.succeeded", {}),
        ("checkout.session.completed", {"metadata": {}}),  # what `stripe trigger` sends
        ("checkout.session.completed", {"payment_status": "unpaid"}),
    ],
    ids=["other-event-type", "no-order-id", "not-paid"],
)
def test_events_that_do_not_pay_an_order_change_nothing(
    client, customer_headers, order, shirt, db_session, event_type, change
):
    response = send(client, event_type, session_for(order) | change)

    assert response.status_code == 200  # any other answer makes Stripe retry for days
    db_session.refresh(order)
    assert order.status == "pending"
    assert cart_lines(client, customer_headers) == [(shirt.id, 2)]


@pytest.fixture
def committing_client(committing_engine):
    """A client whose requests each get their own session and really commit, as in production."""

    def production_like_db():
        with Session(committing_engine, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = production_like_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_a_payment_is_really_committed(committing_client, committing_engine):
    """
    The other tests share one session with the app, so they would pass even if the app
    forgot to commit. Here a fresh session checks what was really saved.
    """
    client = committing_client
    with Session(committing_engine) as db:
        shirt = Product(name="Shirt", price_cents=2000, stock=5)
        db.add(shirt)
        db.commit()
        shirt_id = shirt.id
    client.post("/auth/register", json={"email": "buyer@example.com", "password": "buyer-password"})
    token = client.post(
        "/auth/login", json={"email": "buyer@example.com", "password": "buyer-password"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    client.post("/cart/items", headers=headers, json={"product_id": shirt_id, "quantity": 2})
    order_id = client.post("/checkout", headers=headers).json()["order_id"]
    with Session(committing_engine) as db:
        session = session_for(db.get(Order, order_id))

    response = send(client, "checkout.session.completed", session)

    assert response.status_code == 200
    with Session(committing_engine) as db:
        order = db.get(Order, order_id)
        assert (order.status, order.stripe_session_id) == ("paid", "cs_test_1")
        assert db.scalars(select(CartItem)).all() == []
        assert db.scalars(select(ProcessedWebhookEvent.stripe_event_id)).all() == ["evt_1"]
