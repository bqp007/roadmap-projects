from datetime import UTC, datetime, timedelta

import jwt
import pytest

from app.core.config import settings
from app.core.security import create_access_token


def test_me_returns_the_logged_in_user(client, customer_headers):
    response = client.get("/me", headers=customer_headers)

    assert response.status_code == 200
    assert response.json()["email"] == "customer@example.com"


def test_me_without_token_returns_401(client):
    response = client.get("/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


@pytest.mark.parametrize(
    "token",
    [
        "not-a-jwt",
        create_access_token(1, "customer", expires_in=timedelta(seconds=-1)),
        jwt.encode(
            {"sub": "1", "exp": datetime.now(UTC) + timedelta(minutes=5)},
            "a-different-secret-that-is-long-enough-for-hs256",
            algorithm="HS256",
        ),
        jwt.encode(
            {"iat": datetime.now(UTC), "exp": datetime.now(UTC) + timedelta(minutes=5)},
            settings.jwt_secret.get_secret_value(),
            algorithm="HS256",
        ),
    ],
    ids=["garbage", "expired", "wrong-secret", "missing_sub"],
)
def test_me_rejects_bad_tokens(client, token):
    response = client.get("/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401


def test_admin_route_forbids_customers(client, customer_headers):
    response = client.get("/admin/users", headers=customer_headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"


def test_admin_route_allows_admins(client, admin_headers):
    response = client.get("/admin/users", headers=admin_headers)

    assert response.status_code == 200
    assert "admin@example.com" in [user["email"] for user in response.json()]


def test_demoted_admin_loses_access_with_an_old_token(client, db_session, admin, admin_headers):
    admin.role = "customer"
    db_session.commit()

    response = client.get("/admin/users", headers=admin_headers)

    assert response.status_code == 403
