from fastapi import FastAPI
from fastapi.responses import RedirectResponse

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
from app.web import admin_routes as admin_pages
from app.web import routes as shop_pages
from app.web.deps import AdminRequired, LoginRequired, redirect_to_login, show_forbidden

app = FastAPI(title="E-Commerce API", version="1.0.0")

register_exception_handlers(app)
app.add_exception_handler(LoginRequired, redirect_to_login)
app.add_exception_handler(AdminRequired, show_forbidden)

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
app.include_router(shop_pages.router)
app.include_router(admin_pages.router)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/shop")
