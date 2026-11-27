from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.order import CheckoutRead
from app.services import orders as order_service

router = APIRouter(tags=["orders"])


@router.post("/checkout", status_code=status.HTTP_201_CREATED, response_model=CheckoutRead)
def checkout(user: CurrentUser, db: DbSession):
    order, checkout_url = order_service.checkout(db, user.id)

    return CheckoutRead(order_id=order.id, checkout_url=checkout_url)
