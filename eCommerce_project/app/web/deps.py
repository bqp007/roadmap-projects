from typing import Annotated
from urllib.parse import quote

import jwt
from fastapi import Cookie, Depends, Request
from fastapi.responses import RedirectResponse

from app.api.deps import DbSession
from app.core.security import decode_access_token
from app.models.user import Role, User
from app.web.templates import render

COOKIE_NAME = "access_token"


def get_page_user(
    db: DbSession, access_token: Annotated[str | None, Cookie()] = None
) -> User | None:
    """
    The logged-in user, from the access token cookie.
    None for a visitor.
    """

    if access_token is None:
        return None
    try:
        user_id = int(decode_access_token(access_token)["sub"])
    except jwt.InvalidTokenError, ValueError:
        return None

    return db.get(User, user_id)


PageUser = Annotated[User | None, Depends(get_page_user)]


class LoginRequired(Exception):
    """
    Raised for a visitor on a page that needs an account.
    Answered with a redirect.
    """

    def __init__(self, next_page: str) -> None:
        super().__init__(next_page)
        self.next_page = next_page


def require_shopper(request: Request, user: PageUser) -> User:
    if user is None:
        # After logging in, come back to this page. A form post cannot be replayed
        # after a redirect, so it comes back to the shop instead.
        next_page = request.url.path if request.method == "GET" else "/shop"
        if request.method == "GET" and request.url.query:
            next_page += f"?{request.url.query}"

        raise LoginRequired(next_page)

    return user


ShopperUser = Annotated[User, Depends(require_shopper)]


async def redirect_to_login(request: Request, exception: LoginRequired) -> RedirectResponse:
    return RedirectResponse(f"/shop/login?next={quote(exception.next_page)}", status_code=303)


class AdminRequired(Exception):
    """Raised for a logged-in customer on an admin page. Answered with a 403 page."""

    def __init__(self, user: User) -> None:
        super().__init__(user.email)
        self.user = user


def require_page_admin(user: ShopperUser) -> User:
    # ShopperUser first: a visitor is sent to the login page, a customer gets the 403.
    if user.role != Role.ADMIN:
        raise AdminRequired(user)

    return user


AdminPageUser = Annotated[User, Depends(require_page_admin)]


async def show_forbidden(request: Request, exception: AdminRequired):
    return render(request, "forbidden.html", exception.user, status_code=403)
