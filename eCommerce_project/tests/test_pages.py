import pytest

from app.models.order import Order, OrderItem
from app.models.user import User

LOGIN = {"email": "customer@example.com", "password": "correct-password"}  # see conftest


@pytest.fixture
def shopper(client, customer_headers):
    """
    The test client, logged in through the login form.
    The cookie stays on the client.
    """
    response = client.post("/shop/login", data=LOGIN, follow_redirects=False)
    assert response.status_code == 303

    return client


def cart_lines(client, headers):
    items = client.get("/cart", headers=headers).json()["items"]

    return [(item["product_id"], item["quantity"]) for item in items]


def test_the_shop_lists_active_products_and_searches_them(client, make_product):
    make_product(name="Linen Shirt")
    make_product(name="Wool Sweater")
    make_product(name="Hidden Hat", is_active=False)

    everything = client.get("/shop")
    shirts = client.get("/shop?q=shirt")

    assert everything.status_code == 200
    assert "Linen Shirt" in everything.text
    assert "Wool Sweater" in everything.text
    assert "Hidden Hat" not in everything.text
    assert "Linen Shirt" in shirts.text
    assert "Wool Sweater" not in shirts.text


def test_an_empty_category_field_means_every_category(client, make_product):
    """The search form always sends ?category=, empty when "All" is chosen."""
    make_product(name="Linen Shirt")

    response = client.get("/shop?q=&category=")

    assert "Linen Shirt" in response.text


def test_text_from_the_database_is_escaped(client, make_product):
    """A product name is data, not HTML. Unescaped, it could run a script in every visitor's page."""
    make_product(name="<script>alert(1)</script>")

    response = client.get("/shop")

    assert "<script>alert(1)</script>" not in response.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text


def test_a_hidden_product_page_is_an_html_404(client, make_product):
    product = make_product(is_active=False)

    response = client.get(f"/shop/products/{product.id}")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("text/html")


def test_logging_in_sets_a_cookie_scripts_cannot_read(client, customer_headers):
    response = client.post("/shop/login", data=LOGIN, follow_redirects=False)

    assert response.status_code == 303
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("access_token=")
    assert "httponly" in cookie
    assert "samesite=lax" in cookie
    assert "customer@example.com" in client.get("/shop").text  # the next page knows the user


def test_a_wrong_password_shows_the_form_again_without_a_cookie(client, customer_headers):
    response = client.post("/shop/login", data={**LOGIN, "password": "wrong-password"})

    assert response.status_code == 401
    assert "Invalid email or password." in response.text
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize(
    ("next_page", "lands_on"),
    [
        ("/shop/cart", "/shop/cart"),
        ("https://evil.example/shop", "/shop"),  # an open redirect would send users to a fake site
        ("//evil.example/shop", "/shop"),  # the browser reads "//host" as another site too
    ],
    ids=["shop-page", "other-site", "scheme-relative"],
)
def test_after_login_only_shop_pages_are_followed(client, customer_headers, next_page, lands_on):
    response = client.post(f"/shop/login?next={next_page}", data=LOGIN, follow_redirects=False)

    assert response.headers["location"] == lands_on


def test_pages_that_need_an_account_send_visitors_to_the_login(client):
    response = client.get("/shop/cart", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/shop/login?next=/shop/cart"


def test_a_forged_or_expired_cookie_counts_as_a_visitor(client):
    client.cookies.set("access_token", "not-a-real-token")

    response = client.get("/shop/cart", follow_redirects=False)

    assert response.status_code == 303  # to the login page, not a 500


def test_registering_logs_the_new_customer_in(client):
    response = client.post(
        "/shop/register", data={"email": "new@example.com", "password": "new-password"}
    )

    assert response.status_code == 200
    assert "new@example.com" in response.text  # landed on the shop, logged in


@pytest.mark.parametrize(
    ("form", "status", "message"),
    [
        ({"email": "customer@example.com", "password": "other-password"}, 409, "already exists"),
        ({"email": "new@example.com", "password": "short"}, 422, "at least 8 characters"),
    ],
    ids=["taken-email", "short-password"],
)
def test_a_refused_registration_shows_the_form_again(
    client, customer_headers, form, status, message
):
    response = client.post("/shop/register", data=form)

    assert response.status_code == status
    assert message in response.text
    assert "set-cookie" not in response.headers


def test_logging_out_forgets_the_user(shopper):
    shopper.post("/shop/logout")

    response = shopper.get("/shop/cart", follow_redirects=False)

    assert response.status_code == 303  # back to the login page


def test_the_cart_page_adds_changes_and_removes_items(shopper, customer_headers, make_product):
    shirt = make_product(name="Linen Shirt", price_cents=2000, stock=5)

    shopper.post("/shop/cart/items", data={"product_id": shirt.id, "quantity": 2})
    page = shopper.get("/shop/cart")
    shopper.post(f"/shop/cart/items/{shirt.id}", data={"quantity": 3})
    changed = cart_lines(shopper, customer_headers)
    shopper.post(f"/shop/cart/items/{shirt.id}", data={"quantity": 0})

    assert "Linen Shirt" in page.text
    assert "$40.00" in page.text  # 2 x $20.00
    assert changed == [(shirt.id, 3)]
    assert cart_lines(shopper, customer_headers) == []


def test_adding_more_than_the_stock_shows_the_product_page_with_the_error(
    shopper, customer_headers, make_product
):
    shirt = make_product(name="Linen Shirt", stock=1)

    response = shopper.post("/shop/cart/items", data={"product_id": shirt.id, "quantity": 2})

    assert response.status_code == 409
    assert "Linen Shirt" in response.text
    assert "Only 1 of product" in response.text
    assert cart_lines(shopper, customer_headers) == []


def test_checking_out_sends_the_browser_to_stripe(shopper, make_product):
    shirt = make_product(stock=5)
    shopper.post("/shop/cart/items", data={"product_id": shirt.id, "quantity": 1})

    response = shopper.post("/shop/checkout", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "https://checkout.stripe.com/c/pay/cs_test_1"


def test_checking_out_an_empty_cart_shows_the_cart_with_the_error(shopper):
    response = shopper.post("/shop/checkout")

    assert response.status_code == 400
    assert "Your cart is empty." in response.text
    assert "Nothing in your cart yet" in response.text  # the cart page, not a JSON error


@pytest.fixture
def orders(shopper, client, customer_headers, make_product, db_session):
    """One pending order of the logged-in customer, one paid order of someone else."""
    shirt = make_product(name="Linen Shirt")
    me = client.get("/me", headers=customer_headers).json()["id"]
    other = User(email="other@example.com", password_hash="not-a-real-hash")
    db_session.add(other)
    db_session.flush()

    def order(user_id, status, name):
        item = OrderItem(product_id=shirt.id, product_name=name, unit_price_cents=1, quantity=1)
        new = Order(user_id=user_id, status=status, total_cents=1, items=[item])
        db_session.add(new)
        db_session.commit()
        return new

    return {
        "mine": order(me, "pending", "My Shirt"),
        "theirs": order(other.id, "paid", "Their Shirt"),
    }


def test_the_orders_page_shows_only_my_orders(shopper, orders):
    response = shopper.get("/shop/orders")

    assert f"Order #{orders['mine'].id}" in response.text
    assert f"Order #{orders['theirs'].id}" not in response.text
    assert shopper.get(f"/shop/orders/{orders['theirs'].id}").status_code == 404


def test_the_success_page_does_not_claim_payment_before_the_webhook(shopper, orders):
    """Anyone can open the success URL. Only the webhook knows whether the order was paid."""
    response = shopper.get(f"/shop/orders/{orders['mine'].id}?checkout=success")

    assert response.status_code == 200
    assert "waiting for the payment confirmation" in response.text
