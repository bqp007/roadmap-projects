import pytest

from app.models.user import User
from tests.conftest import PASSWORD


def test_register_creates_customer_and_never_returns_password(client, db_session):
    response = client.post(
        "/auth/register", json={"email": "New@Example.com", "password": PASSWORD}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new@example.com"
    assert body["role"] == "customer"
    assert "password" not in body and "password_hash" not in body
    assert db_session.get(User, body["id"]).password_hash != PASSWORD


def test_register_rejects_duplicate_email_ignoring_case(client):
    client.post("/auth/register", json={"email": "shopper@example.com", "password": PASSWORD})

    response = client.post(
        "/auth/register", json={"email": "SHOPPER@example.com", "password": PASSWORD}
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"


def test_register_rejects_a_role_field(client):
    response = client.post(
        "/auth/register",
        json={"email": "sneaky@example.com", "password": PASSWORD, "role": "admin"},
    )

    assert response.status_code == 422


def test_register_rejects_short_password(client):
    response = client.post("/auth/register", json={"email": "a@example.com", "password": "short"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_login_returns_bearer_token(client):
    client.post("/auth/register", json={"email": "shopper@example.com", "password": PASSWORD})

    response = client.post(
        "/auth/login", json={"email": "shopper@example.com", "password": PASSWORD}
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


@pytest.mark.parametrize(
    ("email", "password"),
    [("shopper@example.com", "wrong-password"), ("nobody@example.com", PASSWORD)],
)
def test_login_gives_same_401_for_wrong_password_and_unknown_email(client, email, password):
    client.post("/auth/register", json={"email": "shopper@example.com", "password": PASSWORD})

    response = client.post("/auth/login", json={"email": email, "password": password})

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password."
