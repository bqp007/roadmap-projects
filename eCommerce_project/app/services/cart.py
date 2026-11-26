from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, OutOfStockError, UnprocessableError
from app.models.cart import Cart, CartItem
from app.models.product import Product
from app.schemas.cart import CartIssue, CartLine, CartRead

#### HELPER FUNCTIONS


def _issue(product: Product, quantity: int) -> CartIssue | None:
    if not product.is_active:
        return CartIssue.UNAVAILABLE
    if quantity > product.stock:
        return CartIssue.NOT_ENOUGH_STOCK

    return None


def _check_stock(product: Product, quantity: int) -> None:
    """A courtesy check: the binding stock check happens at checkout (step 6)."""
    available = product.stock if product.is_active else 0
    if quantity > available:
        raise OutOfStockError(
            f"Only {available} of product {product.id} available.",
            details={"product_id": product.id, "available": available},
        )


def _touch_cart(db: Session, user_id: int) -> int:
    """
    Return the id of the user's cart, creating it
    on the first use and sets its updated_at.
    """
    return db.scalar(
        insert(Cart)
        .values(user_id=user_id)
        .on_conflict_do_update(index_elements=[Cart.user_id], set_={"updated_at": func.now()})
        .returning(Cart.id)
    )


def _get_item(db: Session, user_id: int, product_id: int) -> CartItem:
    item = db.scalar(
        select(CartItem)
        .join(Cart, CartItem.cart_id == Cart.id)
        .where(Cart.user_id == user_id, CartItem.product_id == product_id)
    )
    if item is None:
        raise NotFoundError(f"Product {product_id} is not in the cart.")

    return item


#### MAIN FUNCTIONS


def get_cart(db: Session, user_id: int) -> CartRead:
    """
    The user's cart with current prices.
    A user without a cart gets an empty one.
    """

    rows = db.execute(
        select(CartItem.quantity, Product)
        .join(Product, CartItem.product_id == Product.id)
        .join(Cart, CartItem.cart_id == Cart.id)
        .where(Cart.user_id == user_id)
        .order_by(CartItem.id)
    ).all()

    lines = [
        CartLine(
            product_id=product.id,
            name=product.name,
            unit_price_cents=product.price_cents,
            quantity=quantity,
            line_total_cents=product.price_cents * quantity,
            issue=_issue(product, quantity),
        )
        for quantity, product in rows
    ]

    return CartRead(items=lines, subtotal_cents=sum(line.line_total_cents for line in lines))


def add_item(db: Session, user_id: int, product_id: int, quantity: int) -> CartRead:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise UnprocessableError(
            f"Product {product_id} is not found.", details={"field": "product_id"}
        )

    in_cart = db.scalar(
        select(CartItem.quantity)
        .join(Cart, CartItem.cart_id == Cart.id)
        .where(Cart.user_id == user_id, CartItem.product_id == product_id)
    )

    _check_stock(product, (in_cart or 0) + quantity)

    cart_id = _touch_cart(db, user_id)
    # Insert the line, or add to its quantity if the product is already in the cart.
    # One statement, so two quick clicks on "Add to cart" cannot both insert.
    insert_item = insert(CartItem).values(cart_id=cart_id, product_id=product_id, quantity=quantity)
    db.execute(
        insert_item.on_conflict_do_update(
            index_elements=[CartItem.cart_id, CartItem.product_id],
            set_={"quantity": CartItem.quantity + insert_item.excluded.quantity},
        )
    )
    db.commit()

    return get_cart(db, user_id)


def set_item_quantity(db: Session, user_id: int, product_id: int, quantity: int) -> CartRead:
    item = _get_item(db, user_id, product_id)
    if quantity == 0:
        db.delete(item)
    else:
        _check_stock(db.get(Product, product_id), quantity)
        item.quantity = quantity

    _touch_cart(db, user_id)
    db.commit()

    return get_cart(db, user_id)


def remove_item(db: Session, user_id: int, product_id: int) -> CartRead:
    db.delete(_get_item(db, user_id, product_id))
    _touch_cart(db, user_id)
    db.commit()

    return get_cart(db, user_id)


def clear_cart(db: Session, user_id: int) -> CartRead:
    cart_id = _touch_cart(db, user_id)
    db.execute(delete(CartItem).where(CartItem.cart_id == cart_id))
    db.commit()

    return get_cart(db, user_id)
