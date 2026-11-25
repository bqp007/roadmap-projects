from fastapi import APIRouter

from app.api.deps import DbSession
from app.schemas.category import CategoryRead
from app.services import products as product_service

router = APIRouter(prefix="/categories", tags=["products"])


@router.get("", response_model=list[CategoryRead])
def list_categories(db: DbSession):
    return product_service.list_categories(db)
