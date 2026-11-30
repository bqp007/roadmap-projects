"""
The shop's HTML pages. Call the same services as the JSON API.
The browser proves who it is with the access_token cookie instead of an Authorization header.
"""

from math import ceil
from typing import Annotated

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError

from app.api.deps import DbSession, PathId
from app.core.config import settings
from app.core.errors import AppError, NotFoundError
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.common import MAX_DB_INT, DbId, PageQuery
from app.schemas.product import MAX_STOCK, ProductSearch, ProductSort
from app.schemas.user import UserCreate
from app.services import cart as cart_service
from app.services import orders as order_service
from app.services import products as product_service
from app.services import users as user_service
from app.web.deps import COOKIE_NAME, PageUser, ShopperUser
from app.web.templates import render

# include_in_schema=False: the pages are not part of the API, so /docs does not list them.
router = APIRouter(prefix="/shop", include_in_schema=False)

PageNumber = Annotated[int, Query(ge=1, le=MAX_DB_INT)]
NextPage = Annotated[str, Query(alias="next")]  # ?next=: where to go after logging in.


def redirect(url: str) -> RedirectResponse:
    # 303 See Other: the browser follows with a GET, so reloading the next page
    # does not post the form a second time.
    return RedirectResponse(url, status_code=303)


# --- Account ---


@router.get("/register")
def register_page(request: Request, user: PageUser):
    return render(request, "register.html", user)


@router.post("/register")
def register(
    request: Request, db: DbSession, email: Annotated[str, Form()], password: Annotated[str, Form()]
):
    try:
        user = user_service.register_user(db, UserCreate(email=email, password=password))
    except ValidationError as error:
        message = "; ".join(f"{err['loc'][-1]}: {err['msg']}" for err in error.errors())

        return render(request, "register.html", None, status_code=422, error=message, email=email)
    except AppError as error:
        return render(
            request,
            "register.html",
            None,
            status_code=error.status_code,
            error=error.message,
            email=email,
        )

    return logged_in(user, "/shop")


@router.get("/login")
def login_page(request: Request, user: PageUser, next_page: NextPage = "/shop"):
    return render(request, "login.html", user, next_page=next_page)


@router.post("/login")
def login(
    request: Request,
    db: DbSession,
    email: Annotated[str, Form()],
    password: Annotated[str, Form()],
    next_page: NextPage = "/shop",
):
    try:
        user = user_service.authenticate_user(db, email, password)
    except AppError as error:
        return render(
            request,
            "login.html",
            None,
            status_code=error.status_code,
            error=error.message,
            email=email,
            next_page=next_page,
        )

    return logged_in(user, safe_next_page(next_page))


@router.post("/logout")
def logout():
    response = redirect("/shop")
    response.delete_cookie(COOKIE_NAME)

    return response


def logged_in(user: User, next_page: str) -> RedirectResponse:
    """
    Redirect to next_page with the user's token in a cookie the browser sends from now on.
    """
    response = redirect(next_page)
    response.set_cookie(
        COOKIE_NAME,
        create_access_token(user.id, user.role),
        max_age=settings.jwt_expire_minutes * 60,  # the cookie ends with the token
        httponly=True,  # page scripts cannot read it, so an XSS bug cannot steal the token
        samesite="lax",  # not sent with forms posted from other sites (CSRF protection)
        secure=settings.client_url.startswith("https://"),  # HTTPS only, once the site has it
    )
    return response


def safe_next_page(next_page: str) -> str:
    """
    Follow ?next= only to a shop page. Anyone can send a victim a login link
    with ?next=https://fake-shop.example, which would land them on a copy of our site.
    """
    return next_page if next_page.startswith("/shop") else "/shop"


# --- PRODUCTS ---


@router.get("")
def product_list(
    request: Request,
    db: DbSession,
    user: PageUser,
    q: Annotated[str, Query(max_length=100)] = "",
    category: Annotated[str, Query(max_length=100)] = "",
    sort: ProductSort = ProductSort.NEWEST,
    page: PageNumber = 1,
):
    search = ProductSearch(q=q or None, category=category or None, sort=sort, page=page)
    products, total = product_service.search_products(db, search)

    return render(
        request,
        "products.html",
        user,
        products=products,
        total=total,
        pages=ceil(total / search.limit),
        search=search,
        categories=product_service.list_categories(db),
    )


@router.get("/products/{product_id}")
def product_page(request: Request, product_id: PathId, db: DbSession, user: PageUser):
    return show_product(request, db, user, product_id)


def show_product(request, db, user, product_id: int, error: AppError | None = None):
    try:
        product = product_service.get_active_product(db, product_id)
    except NotFoundError as not_found:
        return render(request, "not_found.html", user, status_code=404, message=not_found.message)

    if error is None:
        return render(request, "product.html", user, product=product)

    return render(
        request,
        "product.html",
        user,
        status_code=error.status_code,
        error=error.message,
        product=product,
    )


# ---- Cart and checkout ----


@router.get("/cart")
def cart_page(request: Request, db: DbSession, user: ShopperUser):
    return show_cart(request, db, user)


def show_cart(request, db, user, error: AppError | None = None):
    """The cart page, with the error of a failed cart change or checkout if there is one."""
    cart = cart_service.get_cart(db, user.id)
    if error is None:
        return render(request, "cart.html", user, cart=cart)

    return render(
        request, "cart.html", user, status_code=error.status_code, error=error.message, cart=cart
    )


@router.post("/cart/items")
def add_to_cart(
    request: Request,
    db: DbSession,
    user: ShopperUser,
    product_id: Annotated[DbId, Form()],
    quantity: Annotated[int, Form(ge=1, le=MAX_STOCK)] = 1,
):
    try:
        cart_service.add_item(db, user.id, product_id, quantity)
    except AppError as error:
        return show_product(request, db, user, product_id, error)

    return redirect("/shop/cart")


@router.post("/cart/items/{product_id}")
def set_quantity(
    request: Request,
    product_id: PathId,
    db: DbSession,
    user: ShopperUser,
    quantity: Annotated[int, Form(ge=0, le=MAX_STOCK)],
):
    """HTML forms can only GET or POST, so this POST does what PATCH /cart/items/{id} does."""
    try:
        cart_service.set_item_quantity(db, user.id, product_id, quantity)
    except AppError as error:
        return show_cart(request, db, user, error)

    return redirect("/shop/cart")


@router.post("/checkout")
def checkout(request: Request, db: DbSession, user: ShopperUser):
    try:
        _, checkout_url = order_service.checkout(db, user.id)
    except AppError as error:
        return show_cart(request, db, user, error)

    return redirect(checkout_url)  # Stripe's payment page


# ---- Orders ----


@router.get("/orders")
def orders_page(request: Request, db: DbSession, user: ShopperUser, page: PageNumber = 1):
    paging = PageQuery(page=page)
    orders, total = order_service.list_user_orders(db, user.id, paging)

    return render(
        request, "orders.html", user, orders=orders, page=page, pages=ceil(total / paging.limit)
    )


@router.get("/orders/{order_id}")
def order_page(
    request: Request,
    order_id: PathId,
    db: DbSession,
    user: ShopperUser,
    checkout: str | None = None,
):
    try:
        order = order_service.get_order(db, user.id, order_id)
    except NotFoundError as not_found:
        return render(request, "not_found.html", user, status_code=404, message=not_found.message)

    # Stripe sends the browser to ?checkout=success after paying. That alone proves nothing:
    # anyone can type the URL. The page only says "paid" once the webhook has marked the order.
    return render(request, "order.html", user, order=order, from_checkout=checkout == "success")
