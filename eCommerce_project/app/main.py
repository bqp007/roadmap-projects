from fastapi import FastAPI

from app.api.routes import (
    admin_orders,
    admin_products,
    admin_users,
    auth,
    cart,
    categories,
    health,
    orders,
    products,
    users,
    webhooks,
)
from app.core.errors import register_exception_handlers

app = FastAPI(title="E-Commerce API", version="1.0.0")

register_exception_handlers(app)

app.include_router(admin_orders.router)
app.include_router(admin_products.router)
app.include_router(admin_users.router)
app.include_router(auth.router)
app.include_router(cart.router)
app.include_router(categories.router)
app.include_router(health.router)
app.include_router(orders.router)
app.include_router(products.router)
app.include_router(users.router)
app.include_router(webhooks.router)
