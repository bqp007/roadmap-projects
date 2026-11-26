"""
Development-only routes. Step 7 deletes this.
"""

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import CurrentUser, DbSession, PathId
from app.core.config import settings
from app.schemas.order import OrderRead
from app.services import orders as order_service


def require_dev_routes() -> None:
    """Read on every request (not once at startup), so tests can switch it on and off."""

    if not settings.enable_dev_routes:
        raise HTTPException(status_code=404)  # the same answer as a URL that does not exist.


router = APIRouter(
    prefix="/dev",
    tags=["dev"],
    dependencies=[Depends(require_dev_routes)],
    include_in_schema=settings.enable_dev_routes,  # hidden from /docs when off
)


@router.post("/orders/{order_id}/pay", response_model=OrderRead)
def pay_order(order_id: PathId, user: CurrentUser, db: DbSession):
    return order_service.pay_order_for_development(db, user.id, order_id)
