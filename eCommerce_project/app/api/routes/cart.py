from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession, PathId
from app.schemas.cart import CartItemAdd, CartItemUpdate, CartRead
from app.services import cart as cart_service

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartRead)
def read_cart(user: CurrentUser, db: DbSession):
    return cart_service.get_cart(db, user.id)


@router.delete("", response_model=CartRead)
def clear_cart(user: CurrentUser, db: DbSession):
    return cart_service.clear_cart(db, user.id)


@router.post("/items", response_model=CartRead)
def add_item(data: CartItemAdd, user: CurrentUser, db: DbSession):
    return cart_service.add_item(db, user.id, data.product_id, data.quantity)


@router.patch("/items/{product_id}", response_model=CartRead)
def set_item_quantity(product_id: PathId, data: CartItemUpdate, user: CurrentUser, db: DbSession):
    return cart_service.set_item_quantity(db, user.id, product_id, data.quantity)


@router.delete("/items/{product_id}", response_model=CartRead)
def remove_item(product_id: PathId, user: CurrentUser, db: DbSession):
    return cart_service.remove_item(db, user.id, product_id)
