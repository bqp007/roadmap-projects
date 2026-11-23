from fastapi import FastAPI

from app.api.routes import admin_users, auth, health, users
from app.core.errors import register_exception_handlers

app = FastAPI(title="E-Commerce API", version="1.0.0")

register_exception_handlers(app)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin_users.router)
