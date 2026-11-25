"""Insert demo categories and products. Safe to run more than once.

Usage:
    uv run python -m scripts.seed
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.models.category import Category
from app.models.product import Product

CATEGORIES = [
    # (name, slug)
    ("Men", "men"),
    ("Women", "women"),
    ("Accessories", "accessories"),
]

PRODUCTS = [
    # (name, description, price_cents, stock, category slug)
    ("Classic T-Shirt", "Soft cotton crew-neck tee.", 1999, 50, "men"),
    ("Slim Jeans", "Stretch denim with a slim fit.", 4999, 30, "men"),
    ("Linen Summer Dress", "Light and breathable.", 5999, 20, "women"),
    ("Merino Sweater", "Warm, fine merino wool.", 7999, 15, "women"),
    ("Leather Belt", "Full-grain leather, brass buckle.", 2999, 40, "accessories"),
    ("Canvas Tote Bag", "Sturdy everyday bag.", 2499, 0, "accessories"),  # out of stock
]


def seed(db: Session) -> tuple[int, int]:
    """Insert whatever is missing. Returns (categories created, products created)."""
    categories_created = 0
    by_slug: dict[str, Category] = {}
    for name, slug in CATEGORIES:
        category = db.scalar(select(Category).where(Category.slug == slug))
        if category is None:
            category = Category(name=name, slug=slug)
            db.add(category)
            categories_created += 1
        by_slug[slug] = category
    db.flush()  # sends the INSERTs now, so the new categories get their ids

    products_created = 0
    for name, description, price_cents, stock, slug in PRODUCTS:
        if db.scalar(select(Product).where(Product.name == name)) is None:
            db.add(
                Product(
                    name=name,
                    description=description,
                    price_cents=price_cents,
                    stock=stock,
                    category_id=by_slug[slug].id,
                )
            )
            products_created += 1

    db.commit()
    return categories_created, products_created


def main() -> None:
    with SessionLocal() as db:
        categories, products = seed(db)
    print(f"Created {categories} categories and {products} products.")


if __name__ == "__main__":
    main()
