from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import DbSession, PathId
from app.schemas.common import Page
from app.schemas.product import ProductRead, ProductSearch
from app.services import products as product_service

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_model=Page[ProductRead])
def list_products(search: Annotated[ProductSearch, Query()], db: DbSession):
    products, total = product_service.search_products(db, search)

    return {"data": products, "page": search.page, "limit": search.limit, "total": total}


@router.get("/{product_id}", response_model=ProductRead)
def get_product(product_id: PathId, db: DbSession):
    return product_service.get_active_product(db, product_id)
