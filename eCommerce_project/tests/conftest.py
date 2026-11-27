from types import SimpleNamespace

import pytest
import stripe
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import models  # noqa: F401 (registers every table on Base.metadata)
from app.core.config import settings
from app.core.db import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models.category import Category
from app.models.product import Product
from app.models.user import Role, User
from app.services import payments

if not settings.test_database_url:
    raise RuntimeError("TEST_DATABASE_URL is not set. Add it to .env file.")
if settings.test_database_url == settings.database_url:
    raise RuntimeError("TEST_DATABASE_URL must point to a different database than DATABASE_URL.")

test_engine = create_engine(settings.test_database_url)

PASSWORD = "correct-password"


@pytest.fixture(scope="session", autouse=True)
def create_test_tables():
    """
    Build every table once per test run, and drop them all afterwards.
    """
    Base.metadata.drop_all(test_engine)  # left-overs from a run that crashed
    Base.metadata.create_all(test_engine)
    yield
    Base.metadata.drop_all(test_engine)


@pytest.fixture
def db_session():
    """
    A session whose changes are rolled back after each test, even its commits.
    """
    connection = test_engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    yield session
    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def client(db_session):
    """
    A test client whose requests use the test session instead of the real DB.
    """
    app.dependency_overrides[get_db] = lambda: db_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def login_headers(client, email: str) -> dict:
    response = client.post("/auth/login", json={"email": email, "password": PASSWORD})

    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def customer_headers(client):
    client.post("/auth/register", json={"email": "customer@example.com", "password": PASSWORD})

    return login_headers(client, "customer@example.com")


@pytest.fixture
def admin(db_session):
    user = User(email="admin@example.com", password_hash=hash_password(PASSWORD), role=Role.ADMIN)
    db_session.add(user)
    db_session.commit()

    return user


@pytest.fixture
def admin_headers(client, admin):
    return login_headers(client, admin.email)


@pytest.fixture
def category(db_session):
    category = Category(name="Men", slug="men")
    db_session.add(category)
    db_session.commit()
    return category


@pytest.fixture
def make_product(db_session):
    """A factory: each call inserts one product. Pass only the fields the test cares about."""

    def make(**fields):
        product = Product(**{"name": "Test Product", "price_cents": 1000, "stock": 5, **fields})
        db_session.add(product)
        db_session.commit()
        return product

    return make


@pytest.fixture
def committing_engine():
    """
    The test database without the per-test rollback, for tests that need several
    connections at once (two checkouts racing). Their commits are real,
    so every table is emptied afterwards.
    """
    yield test_engine
    with test_engine.begin() as connection:
        for table in reversed(Base.metadata.sorted_tables):
            connection.execute(table.delete())


@pytest.fixture
def committing_client(committing_engine):
    """A client whose requests each get their own session and really commit, as in production."""

    def production_like_db():
        with Session(committing_engine, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = production_like_db
    yield TestClient(app)
    app.dependency_overrides.clear()


class FakeStripe:
    """
    Stands in for the Stripe API. Records the Checkout Sessions the app asks for,
    or fails like a Stripe outage when `down` is True.
    """

    def __init__(self):
        self.sessions = []  # the params of every session the app created
        self.down = False

    def send_checkout_session(self, params):
        if self.down:
            raise stripe.APIConnectionError("Could not connect to Stripe (fake outage).")
        self.sessions.append(params)
        session_id = f"cs_test_{len(self.sessions)}"

        return SimpleNamespace(id=session_id, url=f"https://checkout.stripe.com/c/pay/{session_id}")


@pytest.fixture(autouse=True)
def fake_stripe(monkeypatch):
    """Every test gets the fake (autouse), so no test ever calls the real Stripe client."""
    fake = FakeStripe()

    monkeypatch.setattr(payments, "send_checkout_session", fake.send_checkout_session)

    return fake
