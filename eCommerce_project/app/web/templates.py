from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from app.models.user import User


# Jinja2Templates turns autoescaping on for .html files: {{ value }} is always shown as text,
# so a product named "<script>..." cannot run code in a visitor's browser.
templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def money(cents: int) -> str:
    """1999 -> $19.99. v1 sells in USD only"""

    return f"${cents / 100:,.2f}"


templates.env.filters["money"] = money  # in a template: {{product.price_cents | money}}


def render(request: Request, name: str, user: User | None, status_code: int = 200, **context):
    """Render a page. Every page gets `user` for the header (None for a visitor)."""

    return templates.TemplateResponse(
        request, name, {"user": user, **context}, status_code=status_code
    )
