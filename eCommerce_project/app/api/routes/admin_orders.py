from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, PathId, require_admin
from app.schemas.common import Page
from app.schemas.order import AdminOrderRead, AdminOrderSearch, OrderStatusUpdate
from app.services import orders as order_service

router = APIRouter(prefix="/admin/orders", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("", response_model=Page[AdminOrderRead])
def list_all_orders(search: Annotated[AdminOrderSearch, Query()], db: DbSession):
    orders, total = order_service.list_all_orders(db, search)

    return {"data": orders, "page": search.page, "limit": search.limit, "total": total}


@router.patch("/{order_id}", response_model=AdminOrderRead)
def change_order_status(order_id: PathId, data: OrderStatusUpdate, db: DbSession):
    return order_service.change_order_status(db, order_id, data.status)
