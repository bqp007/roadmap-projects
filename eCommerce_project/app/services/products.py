from collections.abc import Sequence

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, UnprocessableError
from app.models.category import Category
from app.models.product import Product
from app.schemas.product import ProductCreate, ProductSearch, ProductSort, ProductUpdate


def list_categories(db: Session) -> Sequence[Category]:
    return db.scalars(select(Category).order_by(Category.name)).all()


# Each allowed sort value maps to fixed columns. The user's text never reaches ORDER BY.
# Product.id is the tie-breaker: rows with equal prices (or names, or times)
# keep one fixed order, so no product appears on two pages or on none.
SORT_ORDER = {
    ProductSort.PRICE_ASC: (Product.price_cents.asc(), Product.id.asc()),
    ProductSort.PRICE_DESC: (Product.price_cents.desc(), Product.id.asc()),
    ProductSort.NEWEST: (Product.created_at.desc(), Product.id.desc()),
    ProductSort.NAME: (Product.name.asc(), Product.id.asc()),
}


def search_products(db: Session, search: ProductSearch) -> tuple[Sequence[Product], int]:
    """Return one page of active products and the number of matches on all pages."""
    query = select(Product).where(Product.is_active)

    if search.q:
        # autoescape=True: a % or _ typed by the user matches itself, not "anything".
        query = query.where(
            or_(
                Product.name.icontains(search.q, autoescape=True),
                Product.description.icontains(search.q, autoescape=True),
            )
        )
    if search.category is not None:
        query = query.join(Category).where(Category.slug == search.category)
    if search.min_price is not None:
        query = query.where(Product.price_cents >= search.min_price)
    if search.max_price is not None:
        query = query.where(Product.price_cents <= search.max_price)

    total = db.scalar(select(func.count()).select_from(query.subquery()))
    products = db.scalars(
        query.order_by(*SORT_ORDER[search.sort])
        .offset((search.page - 1) * search.limit)
        .limit(search.limit)
    ).all()

    return products, total


def get_active_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise NotFoundError(f"Product {product_id} is not found.")

    return product


def list_all_products(db: Session) -> Sequence[Product]:
    return db.scalars(select(Product).order_by(Product.id)).all()


def get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise NotFoundError(f"Product {product_id} is not found.")

    return product


def _check_category_exists(db: Session, category_id: int | None) -> None:
    if category_id is not None and db.get(Category, category_id) is None:
        raise UnprocessableError(
            f"Category {category_id} is not found.", details={"field": "category_id"}
        )


def create_product(db: Session, data: ProductCreate) -> Product:
    _check_category_exists(db, data.category_id)
    product = Product(**data.model_dump(mode="json"))
    db.add(product)
    db.commit()
    db.refresh(product)

    return product


def update_product(db: Session, product_id: int, data: ProductUpdate) -> Product:
    product = get_product(db, product_id)
    changes = data.model_dump(mode="json", exclude_unset=True)
    if "category_id" in changes:
        _check_category_exists(db, changes["category_id"])

    for field, value in changes.items():
        setattr(product, field, value)

    db.commit()
    db.refresh(product)

    return product


def deactivate_product(db: Session, product_id: int) -> None:
    product = get_product(db, product_id)
    product.is_active = False
    db.commit()
