from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import DbId
from app.schemas.product import MAX_STOCK


class CartItemAdd(BaseModel):
    """Body of POST /cart/items."""

    model_config = ConfigDict(extra="forbid")

    product_id: DbId
    quantity: int = Field(default=1, ge=1, le=MAX_STOCK)


class CartItemUpdate(BaseModel):
    """
    Body of PATCH /cart/items/{product_id}.
    Quantity 0 removes the item.
    """

    model_config = ConfigDict(extra="forbid")

    quantity: int = Field(ge=0, le=MAX_STOCK)


class CartIssue(StrEnum):
    """Why an item in the cart cannot be bought as it is."""

    UNAVAILABLE = "unavailable"  # product was deactivated
    NOT_ENOUGH_STOCK = "not_enough_stock"  # quantity is more than remaining stock


class CartLine(BaseModel):
    product_id: int
    name: str
    unit_price_cents: int  # the product's price now, not when it was added
    quantity: int
    line_total_cents: int
    issue: CartIssue | None


class CartRead(BaseModel):
    items: list[CartLine]
    subtotal_cents: int
