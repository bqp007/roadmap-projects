from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, UnauthorizedError
from app.core.security import DUMMY_HASH, hash_password, verify_password
from app.models.user import User
from app.schemas.user import UserCreate


def normalize_email(email: str) -> str:
    return email.strip().lower()


def register_user(db: Session, data: UserCreate) -> User:
    user = User(email=normalize_email(data.email), password_hash=hash_password(data.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # UNIQUE constraint on email
        db.rollback()
        raise ConflictError("An account with this email already exists.") from None

    db.refresh(user)  # load values the database filled in (created_at, updated_at, role)

    return user


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == normalize_email(email)))

    if user is None:
        verify_password(password, DUMMY_HASH)  # same amount of work as a real check
        raise UnauthorizedError("Invalid email or password.")

    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password.")

    return user


def list_users(db: Session) -> Sequence[User]:
    return db.scalars(select(User).order_by(User.id)).all()
