# Import every model here, so that Base.metadata knows all tables.
# Alembic (migrations/env.py) and the tests import this package.
from app.models.user import User

__all__ = ["User"]
