from fastapi import FastAPI

from app.api.routes import health
from app.core.errors import register_exception_handlers

app = FastAPI(title="E-Commerce API", version="1.0.0")

register_exception_handlers(app)

app.include_router(health.router)
