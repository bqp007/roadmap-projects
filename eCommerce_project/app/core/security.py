from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

ALGORITHM = "HS256"

# Argon2id with recommended settings
password_hasher = PasswordHash.recommended()

# Used when an email is unknown so a failed login takes as long as a real one
DUMMY_HASH = password_hasher.hash("dummy-password-for-timing")


def hash_password(password: str) -> str:
    """
    Hash a password using Argon2id with recommended settings.
    """
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """
    Verify a password against its hash using Argon2id.
    """
    return password_hasher.verify(password, password_hash)


def create_access_token(user_id: int, role: str, expires_in: timedelta | None = None) -> str:
    """
    Create a JWT access token for a user.

    Parameters
    ----------
    user_id: int
        The ID of the user.
    role: str
        The role of the user.
    expires_in: timedelta | None, optional
        The duration for which the token is valid. If not provided, defaults to settings.jwt_expire_minutes.

    Returns
    -------
    str
        The encoded JWT access token.
    """
    now = datetime.now(UTC)
    token_lifetime = (
        expires_in if expires_in is not None else timedelta(minutes=settings.jwt_expire_minutes)
    )
    claims = {"sub": str(user_id), "role": role, "iat": now, "exp": now + token_lifetime}

    return jwt.encode(claims, settings.jwt_secret.get_secret_value(), algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """
    Decode a JWT access token.
    Raises jwt.InvalidTokenError if it is invalid or expired.

    Parameters
    ----------
    token: str
        The encoded JWT access token.

    Returns
    -------
    dict
        The decoded claims from the JWT access token.
    """
    return jwt.decode(
        token,
        settings.jwt_secret.get_secret_value(),
        algorithms=[ALGORITHM],
        options={"require": ["exp", "iat", "sub"]},
    )


### Explaining the changes made in the code:
# What each part does:

# The claims:
#   sub ("subject") is the user ID. It must be a string: recent PyJWT versions reject a token whose sub is an int, hence str(user_id).
#   iat is "issued at" and exp is "expires at". PyJWT converts the datetimes for you and rejects expired tokens automatically.
#   algorithms=[ALGORITHM]: this pins the algorithm you accept. A classic attack sends a token whose header says "alg": "none" (no signature). Pinning makes the library refuse it.
#   options={"require": [...]}: a token without exp or sub is rejected, instead of living forever.
#   expires_in: normally left empty. The tests pass a negative value to create an already-expired token.
#   DUMMY_HASH: used in the service below. If an unknown email returned instantly but a wrong password took 50 ms, an attacker could time responses to discover which emails are registered. Doing the same work in both cases closes that gap.
