"""
The admin's HTML pages: ship paid orders, add products, edit or hide them.
Every page needs an admin account (AdminPageUser). They call the same services as /admin/*.
"""

import re
from math import ceil
from typing import Annotated, Literal

from fastapi import APIRouter, Form, Query, Request
from pydantic import BaseModel, ValidationError

from app.api.deps import DbSession, PathId
from app.core.errors import AppError, NotFoundError, UnprocessableError
from app.models.order import OrderStatus
from app.models.product import Product
from app.schemas.order import AdminOrderSearch
from app.schemas.product import ProductCreate, ProductUpdate
from app.services import orders as order_service
from app.services import products as product_service
from app.web.deps import AdminPageUser
from app.web.routes import PageNumber, redirect
from app.web.templates import render

router = APIRouter(prefix="/shop/admin", include_in_schema=False)


# ---- Orders ----


@router.get("/orders")
def orders_page(
    request: Request,
    db: DbSession,
    user: AdminPageUser,
    # The filter form sends status="" for "All statuses". Any other unknown value is a 422.
    status: Annotated[OrderStatus | Literal[""], Query()] = "",
    page: PageNumber = 1,
):
    return show_orders(request, db, user, AdminOrderSearch(status=status or None, page=page))


def show_orders(request, db, user, search: AdminOrderSearch, error: AppError | None = None):
    """The order list, with the error of a failed "Mark shipped" if there is one."""
    orders, total = order_service.list_all_orders(db, search)

    return render(
        request,
        "admin/orders.html",
        user,
        status_code=error.status_code if error else 200,
        error=error.message if error else None,
        orders=orders,
        search=search,
        pages=ceil(total / search.limit),
        statuses=list(OrderStatus),
    )


@router.post("/orders/{order_id}/ship")
def ship_order(request: Request, order_id: PathId, db: DbSession, user: AdminPageUser):
    try:
        order_service.change_order_status(db, order_id, OrderStatus.SHIPPED)
    except AppError as error:
        return show_orders(request, db, user, AdminOrderSearch(), error)

    return redirect("/shop/admin/orders")


# ---- Products ----


@router.get("/products")
def products_page(request: Request, db: DbSession, user: AdminPageUser):
    products = product_service.list_all_products(db)  # hidden ones too

    return render(request, "admin/products.html", user, products=products)


# The admin types dollars ("19.99"); the database stores cents (1999). At most 9 digits
# before the point: int() of a very long digit string is slow, and is refused past 4300 digits.
PRICE = re.compile(r"\d{1,9}(\.\d{1,2})?")


def to_cents(price: str) -> int:
    """ "19.99" -> 1999, "20" -> 2000, "0.5" -> 50. Exact: no float on the way."""
    if not PRICE.fullmatch(price.strip()):
        raise UnprocessableError(
            "price: enter dollars and cents, like 19.99", details={"field": "price"}
        )
    dollars, _, cents = price.strip().partition(".")

    return int(dollars) * 100 + int(cents.ljust(2, "0"))


class ProductForm(BaseModel):
    """
    The product form, as the browser sends it. Every value is text: ProductCreate and
    ProductUpdate check it. An unticked checkbox sends nothing, so is_active defaults to False.
    """

    name: str = ""
    description: str = ""
    price: str = ""
    stock: str = ""
    category_id: str = ""
    image_url: str = ""
    is_active: bool = False  # a ticked box sends "on", which pydantic reads as True

    @classmethod
    def from_product(cls, product: Product) -> ProductForm:
        """The current values, for the edit form."""
        return cls(
            name=product.name,
            description=product.description,
            price=f"{product.price_cents // 100}.{product.price_cents % 100:02d}",
            stock=str(product.stock),
            category_id=str(product.category_id or ""),
            image_url=product.image_url or "",
            is_active=product.is_active,
        )

    def fields(self) -> dict:
        """The product's fields. An empty category or image field means "none"."""
        return {
            "name": self.name,
            "description": self.description,
            "price_cents": to_cents(self.price),
            "stock": self.stock,
            "category_id": self.category_id or None,
            "image_url": self.image_url or None,
            "is_active": self.is_active,
        }


ProductFormData = Annotated[ProductForm, Form()]


@router.get("/products/new")
def new_product_page(request: Request, db: DbSession, user: AdminPageUser):
    return show_product_form(request, db, user, ProductForm(is_active=True))


@router.post("/products")
def create_product(request: Request, db: DbSession, user: AdminPageUser, form: ProductFormData):
    try:
        product_service.create_product(db, ProductCreate(**form.fields()))
    except (ValidationError, AppError) as error:
        return show_product_form(request, db, user, form, error=error)

    return redirect("/shop/admin/products")


@router.get("/products/{product_id}")
def edit_product_page(request: Request, product_id: PathId, db: DbSession, user: AdminPageUser):
    try:
        product = product_service.get_product(db, product_id)  # hidden ones too
    except NotFoundError as not_found:
        return render(request, "not_found.html", user, status_code=404, message=not_found.message)

    return show_product_form(request, db, user, ProductForm.from_product(product), product.id)


@router.post("/products/{product_id}")
def update_product(
    request: Request, product_id: PathId, db: DbSession, user: AdminPageUser, form: ProductFormData
):
    # The form sends every field, so every field is set: an empty category removes it.
    try:
        product_service.update_product(db, product_id, ProductUpdate(**form.fields()))
    except (ValidationError, AppError) as error:
        return show_product_form(request, db, user, form, product_id, error)

    return redirect("/shop/admin/products")


def show_product_form(
    request,
    db,
    user,
    form: ProductForm,
    product_id: int | None = None,  # None: a new product
    error: ValidationError | AppError | None = None,
):
    status_code, message = 200, None
    if isinstance(error, ValidationError):
        # The same rules as the /admin/products API, shown as text instead of a JSON 422.
        status_code = 422
        message = "; ".join(f"{e['loc'][-1]}: {e['msg']}" for e in error.errors())
    elif error is not None:
        status_code, message = error.status_code, error.message

    return render(
        request,
        "admin/product_form.html",
        user,
        status_code=status_code,
        error=message,
        form=form,
        product_id=product_id,
        categories=product_service.list_categories(db),
    )
