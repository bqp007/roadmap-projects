from datetime import datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class OrderStatus(StrEnum):
    PENDING = "pending"
    PAID = "paid"
    CANCELLED = "cancelled"
    SHIPPED = "shipped"
    REFUNDED = "refunded"


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'paid', 'cancelled', 'shipped', 'refunded')", name="status_valid"
        ),
        CheckConstraint("total_cents >= 0", name="total_cents_non_negative"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    # No ondelete -> an order is financial record and must outlive changes to users
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[OrderStatus] = mapped_column(
        String(20), default=OrderStatus.PENDING, server_default=OrderStatus.PENDING.value
    )
    total_cents: Mapped[int]
    currency: Mapped[str] = mapped_column(String(3), default="usd", server_default="usd")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # order.items is the list of this order's OrderItem rows.
    # Appending to it and adding the order to the session inserts the items too.
    items: Mapped[list[OrderItem]] = relationship(order_by="OrderItem.id")
    # The Stripe Checkout Session (payment page) for this order. Saved right after Stripe
    # creates it; empty only if Stripe failed. UNIQUE: one payment page never pays two orders.
    stripe_session_id: Mapped[str | None] = mapped_column(String(255), unique=True)


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        CheckConstraint("unit_price_cents >= 0", name="unit_price_cents_non_negative"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"))
    product_name: Mapped[str] = mapped_column(String(200))
    unit_price_cents: Mapped[int]
    quantity: Mapped[int]
