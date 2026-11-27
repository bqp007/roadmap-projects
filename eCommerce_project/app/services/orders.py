from collections.abc import Sequence

from sqlalchemy import Select, delete, func, select, update
from sqlalchemy.orm import Session, selectinload

from app.core.errors import (
    EmptyCartError,
    InvalidStatusTransitionError,
    NotFoundError,
    OutOfStockError,
)
from app.models.cart import Cart, CartItem
from app.models.order import Order, OrderItem, OrderStatus
from app.models.product import Product
from app.schemas.common import PageQuery
from app.schemas.order import AdminOrderSearch
from app.services import payments

# The only status changes an admin may make: new status -> the statuses it may come from.
# Stripe's webhooks make the others (pending -> paid or cancelled); refunds are not built yet.
ADMIN_TRANSITIONS = {OrderStatus.SHIPPED: {OrderStatus.PAID}}


def checkout(db: Session, user_id: int) -> tuple[Order, str]:
    """
    Turn the user's cart into a pending order and reserve its stock, in one transaction.
    Either every item is reserved and the order is saved, or nothing changes.
    The cart stays as it is: paying empties it, so a cancelled payment keeps the cart.
    """

    order = _create_pending_order(db, user_id)

    try:
        session = payments.create_checkout_session(order)

    except Exception:
        cancel_order(db, order.id)
        db.commit()
        raise

    order.stripe_session_id = session.id
    db.commit()

    return order, session.url


def get_order(db: Session, user_id: int, order_id: int) -> Order:
    """One of the user's orders. Another user's order looks exactly like a missing one."""
    order = db.scalar(select(Order).where(Order.id == order_id, Order.user_id == user_id))
    if order is None:
        raise NotFoundError(f"Order {order_id} is not found.")

    return order


def list_user_orders(db: Session, user_id: int, paging: PageQuery) -> tuple[Sequence[Order], int]:
    """One page of the user's orders, newest first, and how many they have on all pages."""
    return _page_of_orders(db, select(Order).where(Order.user_id == user_id), paging)


def list_all_orders(db: Session, search: AdminOrderSearch) -> tuple[Sequence[Order], int]:
    """One page of every customer's orders, newest first, optionally of one status only."""
    query = select(Order)
    if search.status is not None:
        query = query.where(Order.status == search.status)

    return _page_of_orders(db, query, search)


def change_order_status(db: Session, order_id: int, new_status: OrderStatus) -> Order:
    """
    Make an admin status change. ADMIN_TRANSITIONS lists the allowed ones.
    Raises InvalidStatusTransitionError for any other change, such as shipped -> pending.
    """
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id)
        # Lock the row until the commit. Anyone else changing this order at the same moment
        # (another admin, a future refund webhook) waits, then sees the new status.
        .with_for_update()
    )
    if order is None:
        raise NotFoundError(f"Order {order_id} is not found.")
    if order.status not in ADMIN_TRANSITIONS.get(new_status, set()):
        raise InvalidStatusTransitionError(
            f"An order cannot go from {order.status} to {new_status}.",
            details={"from": order.status, "to": new_status},
        )

    order.status = new_status
    db.commit()
    db.refresh(order)  # the database set updated_at

    return order


def mark_order_paid(db: Session, order_id: int) -> bool:
    """
    Move a pending order to paid and empty its owner's cart.
    Returns False, changing nothing, if the order is not pending (already paid, cancelled...).
    Step 7: the Stripe webhook calls this.
    """
    # The status check and the change are one statement, so two calls at once
    # (Stripe sends the same event twice) cannot both pay the order.
    user_id = db.scalar(
        update(Order)
        .where(Order.id == order_id, Order.status == OrderStatus.PENDING)
        .values(status=OrderStatus.PAID, paid_at=func.now())
        .returning(Order.user_id)
    )
    if user_id is None:
        return False

    user_cart = select(Cart.id).where(Cart.user_id == user_id)
    db.execute(delete(CartItem).where(CartItem.cart_id.in_(user_cart)))

    return True


def cancel_order(db: Session, order_id: int) -> bool:
    """
    Move a pending order to cancelled and put its reserved stock back. Does not commit.
    Returns False, without changing anything, if the order is not pending.
    """
    cancelled_id = db.scalar(
        update(Order)
        .where(Order.id == order_id, Order.status == OrderStatus.PENDING)
        .values(status=OrderStatus.CANCELLED)
        .returning(Order.id)
    )
    if cancelled_id is None:
        return False

    items = db.execute(
        select(OrderItem.product_id, OrderItem.quantity)
        .where(OrderItem.order_id == order_id)
        # the same lock order as checkout
        .order_by(OrderItem.product_id)
    ).all()

    for product_id, quantity in items:
        db.execute(
            update(Product).where(Product.id == product_id).values(stock=Product.stock + quantity)
        )

    return True


def _page_of_orders(db: Session, query: Select, paging: PageQuery) -> tuple[Sequence[Order], int]:
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    orders = db.scalars(
        query
        # Load the items of the whole page in one extra query. Without this, building the
        # response loads each order's items with its own query: 22 queries instead of 3
        # for a page of 20 orders (the "N+1 queries" problem).
        .options(selectinload(Order.items))
        # Order.id breaks ties between orders placed at the same instant, so no order
        # appears on two pages or on none.
        .order_by(Order.created_at.desc(), Order.id.desc())
        .offset((paging.page - 1) * paging.limit)
        .limit(paging.limit)
    ).all()

    return orders, total


def _create_pending_order(db: Session, user_id: int) -> Order:
    """
    Save a pending order for the user's cart and reserve its stock, in one transaction.
    Either every item is reserved and the order is saved, or nothing changes.
    """

    cart_items = db.execute(
        select(CartItem.product_id, CartItem.quantity)
        .join(Cart, CartItem.cart_id == Cart.id)
        .where(Cart.user_id == user_id)
        # Reserve in product id order. Two checkouts that share products then lock
        # the rows in the same order, so neither can wait for the other forever (a deadlock).
        .order_by(CartItem.product_id)
    ).all()

    if not cart_items:
        raise EmptyCartError("Your cart is empty.")

    try:
        items = [_reserve(db, product_id, quantity) for product_id, quantity in cart_items]
        order = Order(
            user_id=user_id,
            items=items,
            total_cents=sum(item.unit_price_cents * item.quantity for item in items),
        )
        db.add(order)
        db.commit()

    except Exception:
        db.rollback()
        raise

    return order


def _reserve(db: Session, product_id: int, quantity: int) -> OrderItem:
    """
    Take `quantity` units out of stock and return an order item priced from that same row.
    Raises OutOfStockError if the product is short or no longer sold.
    """
    # Check and decrement in ONE statement. PostgreSQL locks the row while it updates it,
    # so two checkouts racing for the last unit cannot both see "1 left" and both take it.
    product = db.execute(
        update(Product)
        .where(Product.id == product_id, Product.is_active, Product.stock >= quantity)
        .values(stock=Product.stock - quantity)
        .returning(Product.name, Product.price_cents)
    ).one_or_none()
    if product is None:
        raise OutOfStockError(
            f"Product {product_id} is out of stock or no longer sold.",
            details={"product_id": product_id},
        )

    return OrderItem(
        product_id=product_id,
        product_name=product.name,
        unit_price_cents=product.price_cents,
        quantity=quantity,
    )
