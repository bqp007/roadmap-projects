from typing import Annotated

from pydantic import BaseModel, Field

# A PostgreSQL INTEGER column holds at most 2,147,483,647.
MAX_DB_INT = 2_147_483_647

DbId = Annotated[int, Field(ge=1, le=MAX_DB_INT)]


class Page[T](BaseModel):
    """One page of a list. Page[ProductRead] holds ProductRead items."""

    data: list[T]
    page: int
    limit: int
    total: int
