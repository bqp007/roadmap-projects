from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.order import OrderRead
from app.services import orders as order_service

router = APIRouter(tags=["orders"])


@router.post("/checkout", status_code=status.HTTP_201_CREATED, response_model=OrderRead)
def checkout(user: CurrentUser, db: DbSession):
    return order_service.checkout(db, user.id)
