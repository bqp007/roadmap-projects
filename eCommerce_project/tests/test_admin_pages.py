import pytest
from sqlalchemy import func, select

from app.models.order import Order, OrderItem
from app.models.product import Product
from app.models.user import User


def log_in(client, email):
    """Log in through the form. The cookie stays on the client."""
    response = client.post(
        "/shop/login",
        data={"email": email, "password": "correct-password"},  # see conftest
        follow_redirects=False,
    )
    assert response.status_code == 303


@pytest.fixture
def admin_browser(client, admin):
    log_in(client, admin.email)

    return client


def product_form(**changes):
    """A valid product form, as the browser sends it: every value is text."""
    form = {
        "name": "Linen Shirt",
        "description": "",
        "price": "19.99",
        "stock": "5",
        "category_id": "",
        "image_url": "",
        "is_active": "on",  # a ticked checkbox sends "on"
    }

    return {**form, **changes}


def product_count(db_session):
    return db_session.scalar(select(func.count()).select_from(Product))


ADMIN_PAGES = [
    ("GET", "/shop/admin/orders"),
    ("POST", "/shop/admin/orders/1/ship"),
    ("GET", "/shop/admin/products"),
    ("GET", "/shop/admin/products/new"),
    ("POST", "/shop/admin/products"),
    ("GET", "/shop/admin/products/1"),
    ("POST", "/shop/admin/products/1"),
]


@pytest.mark.parametrize(("method", "path"), ADMIN_PAGES)
def test_customers_cannot_use_admin_pages(client, customer_headers, method, path):
    log_in(client, "customer@example.com")

    # follow_redirects=False: a page that wrongly saved and redirected must not pass
    # just because the page it redirects to is guarded.
    response = client.request(
        method, path, data=product_form() if method == "POST" else None, follow_redirects=False
    )

    assert response.status_code == 403
    assert "Admin access required" in response.text


def test_visitors_on_admin_pages_are_sent_to_the_login(client):
    response = client.get("/shop/admin/orders", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/shop/login?next=/shop/admin/orders"


@pytest.fixture
def make_order(db_session, make_product):
    """A factory: each call inserts one order of a customer who is not the admin."""
    shirt = make_product(name="Shirt")
    buyer = User(email="buyer@example.com", password_hash="not-a-real-hash")
    db_session.add(buyer)
    db_session.commit()

    def make(status):
        item = OrderItem(product_id=shirt.id, product_name="Shirt", unit_price_cents=1, quantity=1)
        order = Order(user_id=buyer.id, status=status, total_cents=1, items=[item])
        db_session.add(order)
        db_session.commit()
        return order

    return make


def test_the_admin_sees_every_order_and_filters_by_status(admin_browser, make_order):
    paid = make_order("paid")
    pending = make_order("pending")

    everything = admin_browser.get("/shop/admin/orders?status=")  # "All statuses" sends ""
    only_paid = admin_browser.get("/shop/admin/orders?status=paid")

    assert f"Order #{paid.id}" in everything.text
    assert f"Order #{pending.id}" in everything.text
    assert f"Order #{paid.id}" in only_paid.text
    assert f"Order #{pending.id}" not in only_paid.text


def test_the_admin_ships_a_paid_order(admin_browser, make_order, db_session):
    order = make_order("paid")

    response = admin_browser.post(f"/shop/admin/orders/{order.id}/ship", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/shop/admin/orders"
    db_session.refresh(order)
    assert order.status == "shipped"


def test_shipping_an_unpaid_order_shows_the_list_with_the_error(admin_browser, make_order):
    order = make_order("pending")

    response = admin_browser.post(f"/shop/admin/orders/{order.id}/ship")

    assert response.status_code == 409
    assert "An order cannot go from pending to shipped." in response.text


def test_the_admin_product_list_includes_hidden_products(admin_browser, make_product):
    make_product(name="Hidden Hat", is_active=False)

    response = admin_browser.get("/shop/admin/products")

    assert "Hidden Hat" in response.text


@pytest.mark.parametrize(("price", "cents"), [("19.99", 1999), ("20", 2000), ("0.5", 50)], ids=str)
def test_the_admin_creates_a_product_priced_in_dollars(
    admin_browser, category, db_session, price, cents
):
    form = product_form(price=price, category_id=str(category.id))

    response = admin_browser.post("/shop/admin/products", data=form, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/shop/admin/products"
    product = db_session.scalars(select(Product)).one()
    assert (product.name, product.price_cents, product.stock) == ("Linen Shirt", cents, 5)
    assert (product.category_id, product.image_url, product.is_active) == (
        category.id,
        None,
        True,
    )


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"price": "19.999"}, "price: enter dollars and cents, like 19.99"),
        ({"name": ""}, "name: String should have at least 1 character"),
        ({"category_id": "999999"}, "Category 999999 is not found."),
    ],
    ids=["bad-price", "empty-name", "unknown-category"],
)
def test_a_refused_product_shows_the_form_again(admin_browser, db_session, changes, message):
    response = admin_browser.post("/shop/admin/products", data=product_form(**changes))

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("text/html")  # the form, not a JSON error
    assert message in response.text
    assert product_count(db_session) == 0


def test_the_edit_form_shows_the_current_values(admin_browser, make_product):
    product = make_product(name="Linen Shirt", price_cents=1000)

    response = admin_browser.get(f"/shop/admin/products/{product.id}")

    assert 'value="Linen Shirt"' in response.text
    assert 'value="10.00"' in response.text  # dollars, as the form expects them back
    assert "checked" in response.text  # the product is active


def test_editing_a_missing_product_is_an_html_404(admin_browser):
    response = admin_browser.get("/shop/admin/products/999999")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("text/html")


def test_the_admin_edits_and_hides_a_product(admin_browser, make_product, category, db_session):
    product = make_product(category_id=category.id, image_url="https://img.example/a.png")
    form = product_form(name="Linen Shirt v2", price="25.00", stock="0")
    del form["is_active"]  # an unticked checkbox is not sent at all

    response = admin_browser.post(
        f"/shop/admin/products/{product.id}", data=form, follow_redirects=False
    )

    assert response.status_code == 303
    db_session.refresh(product)
    assert (product.name, product.price_cents, product.stock) == ("Linen Shirt v2", 2500, 0)
    # Empty fields clear the category and the image. Unticked "Active" hides the product.
    assert (product.category_id, product.image_url, product.is_active) == (None, None, False)


def test_a_refused_edit_shows_the_form_again(admin_browser, make_product, db_session):
    product = make_product(name="Linen Shirt", price_cents=1000)

    response = admin_browser.post(
        f"/shop/admin/products/{product.id}", data=product_form(price="ten dollars")
    )

    assert response.status_code == 422
    assert response.headers["content-type"].startswith("text/html")
    assert "price: enter dollars and cents" in response.text
    db_session.refresh(product)
    assert product.price_cents == 1000
