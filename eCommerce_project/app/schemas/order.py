from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.order import OrderStatus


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
