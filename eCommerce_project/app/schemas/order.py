from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.order import OrderStatus
from app.schemas.common import PageQuery


class OrderItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    product_name: str  # as it was when the order was placed
    unit_price_cents: int  # as it was when the order was placed
    quantity: int


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: OrderStatus
    total_cents: int
    currency: str
    created_at: datetime
    updated_at: datetime
    paid_at: datetime | None
    items: list[OrderItemRead]


class CheckoutRead(BaseModel):
    """Response of POST /checkout."""

    order_id: int
    checkout_url: str  # Stripe's payment page: the FE sends the browser here


class AdminOrderRead(OrderRead):
    """An order as the admin sees it: also whose order it is and its Stripe payment page."""

    user_id: int
    stripe_session_id: str | None  # to find the payment in the Stripe dashboard


class AdminOrderSearch(PageQuery):
    """Query params of GET /admin/orders."""

    status: OrderStatus | None = None


class OrderStatusUpdate(BaseModel):
    """Body of PATCH /admin/orders/{id}."""

    model_config = ConfigDict(extra="forbid")

    status: OrderStatus
