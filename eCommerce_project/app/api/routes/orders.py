from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, DbSession, PathId
from app.schemas.common import Page, PageQuery
from app.schemas.order import CheckoutRead, OrderRead
from app.services import orders as order_service

router = APIRouter(tags=["orders"])


@router.post("/checkout", status_code=status.HTTP_201_CREATED, response_model=CheckoutRead)
def checkout(user: CurrentUser, db: DbSession):
    order, checkout_url = order_service.checkout(db, user.id)

    return CheckoutRead(order_id=order.id, checkout_url=checkout_url)


@router.get("/orders", response_model=Page[OrderRead])
def list_my_orders(user: CurrentUser, paging: Annotated[PageQuery, Query()], db: DbSession):
    orders, total = order_service.list_user_orders(db, user.id, paging)

    return {"data": orders, "page": paging.page, "limit": paging.limit, "total": total}


@router.get("/orders/{order_id}", response_model=OrderRead)
def get_my_order(order_id: PathId, user: CurrentUser, db: DbSession):
    return order_service.get_order(db, user.id, order_id)
