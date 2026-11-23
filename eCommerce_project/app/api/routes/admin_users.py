from fastapi import APIRouter, Depends

from app.api.deps import DbSession, require_admin
from app.schemas.user import UserRead
from app.services import users as user_service

# Every route on this router requires an admin.
router = APIRouter(prefix="/admin/users", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("", response_model=list[UserRead])
def list_users(db: DbSession):
    return user_service.list_users(db)
