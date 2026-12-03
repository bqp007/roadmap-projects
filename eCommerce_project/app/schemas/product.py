from datetime import datetime
from enum import StrEnum
from typing import Annotated, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

from app.schemas.common import MAX_DB_INT, DbId

MAX_PRICE_CENTS = 100_000_000
MAX_STOCK = 1_000_000
MAX_IMAGE_URL_LENGTH = 2048  # products.image_url is VARCHAR(2048)


def fits_image_url_column(url: HttpUrl) -> HttpUrl:
    # Checked after pydantic normalizes the URL (e.g. "ü" becomes "%C3%BC"),
    # because the normalized string is what gets stored.
    if len(str(url)) > MAX_IMAGE_URL_LENGTH:
        raise ValueError(f"must be at most {MAX_IMAGE_URL_LENGTH} characters")
    return url


Name = Annotated[str, Field(min_length=1, max_length=200)]
Description = Annotated[str, Field(max_length=5000)]
PriceCents = Annotated[int, Field(ge=0, le=MAX_PRICE_CENTS)]
Stock = Annotated[int, Field(ge=0, le=MAX_STOCK)]
ImageUrl = Annotated[HttpUrl, AfterValidator(fits_image_url_column)]


class ProductCreate(BaseModel):
    """Body of POST /admin/products."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: Name
    description: Description = ""
    price_cents: PriceCents
    stock: Stock = 0
    category_id: DbId | None = None
    image_url: ImageUrl | None = None
    is_active: bool = True


class ProductUpdate(BaseModel):
    """
    Body of PATCH /admin/products/{id}.
    Only the sent fields are changed.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: Name | None = None
    description: Description | None = None
    price_cents: PriceCents | None = None
    stock: Stock | None = None
    category_id: DbId | None = None  # null removes the category
    image_url: ImageUrl | None = None  # null removes the image
    is_active: bool | None = None

    @field_validator("name", "description", "price_cents", "stock", "is_active")
    @classmethod
    def reject_null(cls, value):
        # These columns are NOT NULL.
        if value is None:
            raise ValueError("cannot be null")

        return value


class ProductRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    price_cents: int
    currency: str
    stock: int
    category_id: int | None
    image_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ProductSort(StrEnum):
    """The only values ?sort= accepts. Anything else is 422 error."""

    PRICE_ASC = "price_asc"
    PRICE_DESC = "price_desc"
    NEWEST = "newest"
    NAME = "name"


class ProductSearch(BaseModel):
    """Query params of GET /products."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    q: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=100)  # a category slug
    min_price: PriceCents | None = None
    max_price: PriceCents | None = None
    sort: ProductSort = ProductSort.NEWEST
    page: int = Field(default=1, ge=1, le=MAX_DB_INT)
    limit: int = Field(default=20, ge=1, le=100)

    @model_validator(mode="after")
    def check_price_range(self) -> Self:
        if (
            self.min_price is not None
            and self.max_price is not None
            and self.min_price > self.max_price
        ):
            raise ValueError("min_price must not be greater than max_price")

        return self
