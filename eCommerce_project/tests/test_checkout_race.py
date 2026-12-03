import threading
import time

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.errors import OutOfStockError
from app.models.cart import Cart, CartItem
from app.models.order import Order
from app.models.product import Product
from app.models.user import User
from app.services import orders as order_service


def check_out(engine, user_id, results):
    """Runs in its own thread with its own session, like two requests on a real server."""

    with Session(engine) as db:
        try:
            order_service.checkout(db, user_id)
            results.append("order")
        except OutOfStockError:
            results.append("out of stock")


def wait_for_blocked_queries(engine, count):
    """Wait until `count` queries in this database are waiting for a row lock."""

    query = text(
        "SELECT count(*) FROM pg_stat_activity"
        " WHERE datname = current_database() AND wait_event_type = 'Lock'"
    )
    deadline = time.monotonic() + 5
    with engine.connect() as connection:
        while connection.execute(query).scalar() < count:
            if time.monotonic() > deadline:
                raise TimeoutError(f"{count} queries never started waiting for a lock")
            time.sleep(0.01)


def test_two_checkouts_for_the_last_unit_make_exactly_one_order(committing_engine):
    engine = committing_engine
    with Session(engine) as db:
        product = Product(name="Last One", price_cents=1000, stock=1)
        alice = User(email="alice@example.com", password_hash="unused")
        bob = User(email="bob@example.com", password_hash="unused")
        db.add_all([product, alice, bob])
        db.flush()
        for user in (alice, bob):
            cart = Cart(user_id=user.id)
            db.add(cart)
            db.flush()
            db.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=1))
        db.commit()
        product_id, user_ids = product.id, [alice.id, bob.id]

    results = []
    threads = [threading.Thread(target=check_out, args=(engine, id_, results)) for id_ in user_ids]
    with engine.connect() as blocker:
        # Hold a lock on the product row, so both checkouts reach the stock update and wait.
        # Releasing it starts them at the same moment, every run: no lucky timing needed.
        blocker.execute(select(Product).where(Product.id == product_id).with_for_update())
        for thread in threads:
            thread.start()
        wait_for_blocked_queries(engine, count=2)
        blocker.rollback()
    for thread in threads:
        thread.join(timeout=10)

    assert sorted(results) == ["order", "out of stock"]
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(Order)) == 1
        assert db.get(Product, product_id).stock == 0
