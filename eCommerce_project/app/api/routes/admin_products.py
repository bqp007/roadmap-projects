from fastapi import APIRouter, Depends, status

from app.api.deps import DbSession, PathId, require_admin
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate
from app.services import products as product_service

router = APIRouter(prefix="/admin/products", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("", response_model=list[ProductRead])
def list_all_products(db: DbSession):
    return product_service.list_all_products(db)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=ProductRead)
def create_product(data: ProductCreate, db: DbSession):
    return product_service.create_product(db, data)


@router.patch("/{product_id}", response_model=ProductRead)
def update_product(product_id: PathId, data: ProductUpdate, db: DbSession):
    return product_service.update_product(db, product_id, data)


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_product(product_id: PathId, db: DbSession) -> None:
    product_service.deactivate_product(db, product_id)
