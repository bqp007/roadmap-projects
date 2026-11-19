from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.db import get_db

router = APIRouter(tags=["Health Check"])


@router.get("/health")
def health_check(db: Annotated[Session, Depends(get_db)]) -> JSONResponse:
    """
    Health check endpoint to verify database connectivity.
    """
    try:
        db.execute(text("SELECT 1"))
    except OperationalError:
        return JSONResponse(
            status_code=503, content={"status": "unhealthy", "database": "unreachable"}
        )

    return JSONResponse(status_code=200, content={"status": "healthy", "database": "reachable"})
