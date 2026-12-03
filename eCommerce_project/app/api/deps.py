from typing import Annotated

import jwt
from fastapi import Depends, Path
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import decode_access_token
from app.models.user import Role, User
from app.schemas.common import MAX_DB_INT

# Reads "Authorization: Bearer <token>".
# auto_error=False: we raise our own 401.

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]

# An id in the URL, e.g. /products/{product_id}. Must fit a PostgreSQL INTEGER.
PathId = Annotated[int, Path(ge=1, le=MAX_DB_INT)]


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:

    if credentials is None:
        raise UnauthorizedError("Missing bearer token.")
    try:
        claims = decode_access_token(credentials.credentials)
        user_id = int(claims["sub"])
    except jwt.InvalidTokenError, ValueError:
        raise UnauthorizedError("Invalid or expired token.") from None

    user = db.get(User, user_id)
    if user is None:
        raise UnauthorizedError("Invalid or expired token.")

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != Role.ADMIN:
        raise ForbiddenError("Admin access required.")

    return user


AdminUser = Annotated[User, Depends(require_admin)]
