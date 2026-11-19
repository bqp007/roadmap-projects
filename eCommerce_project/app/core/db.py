from collections.abc import Iterator

from sqlalchemy import MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings

# Predictable names for indexes and constraints -> Alembic can find them later
# Pattern from the SQLAlchemy docs ("Configuring Constraint Naming Convention").add()

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """
    Parent class for all SQLAlchemy models.
    It uses a naming convention for constraints and indexes to ensure that Alembic can find them later.
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


# One engine for the whole app. Keeps a pool of open connections to Postgres.
engine = create_engine(settings.database_url, pool_pre_ping=True)
## pool_pre_ping -> Checks if a connection is still alive before using it. If not, it will be replaced with a new one.

# A factory: calling SessionLocal() gives you a new session.
SessionLocal = sessionmaker(bind=engine, expire_on_commit=True)
## expire_on_commit -> When True, all instances will be fully expired after each commit so that all attribute/object access subsequent to a completed transaction will load from the most recent database state.


def get_db() -> Iterator[Session]:
    """
    FastAPI dependency: one session per request, always closed afterwards.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
