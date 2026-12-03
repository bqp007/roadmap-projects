import pytest
from sqlalchemy.exc import IntegrityError

from app.models.cart import Cart, CartItem


def add(client, headers, product_id, quantity=1):
    return client.post(
        "/cart/items", headers=headers, json={"product_id": product_id, "quantity": quantity}
    )


def lines(response):
    """The cart in a response as [(product_id, quantity), ...]."""
    assert response.status_code == 200, response.json()

    return [(item["product_id"], item["quantity"]) for item in response.json()["items"]]


def test_new_user_has_an_empty_cart(client, customer_headers):
    response = client.get("/cart", headers=customer_headers)

    assert response.status_code == 200
    assert response.json() == {"items": [], "subtotal_cents": 0}


def test_adding_the_same_product_twice_adds_to_its_quantity(client, customer_headers, make_product):
    shirt = make_product(price_cents=1999, stock=10)

    add(client, customer_headers, shirt.id, 2)
    response = add(client, customer_headers, shirt.id, 3)

    assert lines(response) == [(shirt.id, 5)]
    body = response.json()
    assert body["items"][0]["line_total_cents"] == 5 * 1999
    assert body["subtotal_cents"] == 5 * 1999


def test_cannot_add_a_missing_or_inactive_product(client, customer_headers, make_product):
    hidden = make_product(is_active=False)

    for product_id in (hidden.id, 999_999):
        response = add(client, customer_headers, product_id)

        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_adding_more_than_the_stock_is_a_409_and_changes_nothing(
    client, customer_headers, make_product
):
    mug = make_product(stock=5)
    add(client, customer_headers, mug.id, 3)

    response = add(client, customer_headers, mug.id, 3)  # 3 in the cart + 3 more > 5

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OUT_OF_STOCK"
    assert lines(client.get("/cart", headers=customer_headers)) == [(mug.id, 3)]


def test_patch_sets_the_quantity_and_zero_removes_the_item(client, customer_headers, make_product):
    shirt = make_product(stock=10)
    mug = make_product(stock=10)
    add(client, customer_headers, shirt.id)
    add(client, customer_headers, mug.id)

    changed = client.patch(
        f"/cart/items/{shirt.id}", headers=customer_headers, json={"quantity": 4}
    )
    removed = client.patch(f"/cart/items/{mug.id}", headers=customer_headers, json={"quantity": 0})

    assert lines(changed) == [(shirt.id, 4), (mug.id, 1)]
    assert lines(removed) == [(shirt.id, 4)]


def test_patch_above_the_stock_is_a_409(client, customer_headers, make_product):
    mug = make_product(stock=2)
    add(client, customer_headers, mug.id)

    response = client.patch(f"/cart/items/{mug.id}", headers=customer_headers, json={"quantity": 3})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "OUT_OF_STOCK"


def test_delete_removes_one_product_and_delete_cart_empties_it(
    client, customer_headers, make_product
):
    shirt = make_product()
    mug = make_product()
    add(client, customer_headers, shirt.id)
    add(client, customer_headers, mug.id)

    one = client.delete(f"/cart/items/{shirt.id}", headers=customer_headers)
    everything = client.delete("/cart", headers=customer_headers)

    assert lines(one) == [(mug.id, 1)]
    assert lines(everything) == []


@pytest.mark.parametrize("method", ["PATCH", "DELETE"])
def test_changing_a_product_that_is_not_in_the_cart_is_a_404(
    client, customer_headers, make_product, method
):
    product = make_product()

    response = client.request(
        method, f"/cart/items/{product.id}", headers=customer_headers, json={"quantity": 1}
    )

    assert response.status_code == 404


def test_subtotal_follows_price_changes(client, customer_headers, make_product, db_session):
    shirt = make_product(price_cents=2000)
    add(client, customer_headers, shirt.id, 2)

    shirt.price_cents = 1500
    db_session.commit()
    body = client.get("/cart", headers=customer_headers).json()

    assert body["items"][0]["unit_price_cents"] == 1500
    assert body["subtotal_cents"] == 3000


def test_cart_flags_inactive_products_and_quantities_above_stock(
    client, customer_headers, make_product, db_session
):
    shirt = make_product(stock=5)
    mug = make_product(stock=5)
    tee = make_product(stock=5)
    add(client, customer_headers, shirt.id, 3)
    add(client, customer_headers, mug.id)
    add(client, customer_headers, tee.id)

    shirt.stock = 2
    mug.is_active = False
    db_session.commit()
    items = client.get("/cart", headers=customer_headers).json()["items"]

    assert [item["issue"] for item in items] == ["not_enough_stock", "unavailable", None]


def test_each_user_sees_only_their_own_cart(client, customer_headers, make_product):
    shirt = make_product()
    add(client, customer_headers, shirt.id)
    client.post("/auth/register", json={"email": "other@example.com", "password": "other-password"})
    login = client.post(
        "/auth/login", json={"email": "other@example.com", "password": "other-password"}
    )
    other = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert lines(client.get("/cart", headers=other)) == []
    assert client.delete(f"/cart/items/{shirt.id}", headers=other).status_code == 404
    assert lines(client.get("/cart", headers=customer_headers)) == [(shirt.id, 1)]


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/cart/items", {"product_id": 1, "quantity": 0}),
        ("POST", "/cart/items", {"product_id": 1, "quantity": 1_000_001}),
        ("POST", "/cart/items", {"product_id": 99_999_999_999}),
        ("POST", "/cart/items", {"product_id": 1, "price_cents": 1}),
        ("PATCH", "/cart/items/1", {"quantity": -1}),
        ("PATCH", "/cart/items/1", {}),
    ],
    ids=[
        "zero-quantity",
        "huge-quantity",
        "huge-product-id",
        "unknown-field",
        "negative-quantity",
        "missing-quantity",
    ],
)
def test_bad_cart_bodies_are_a_422(client, customer_headers, method, path, body):
    response = client.request(method, path, headers=customer_headers, json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_database_refuses_a_zero_quantity(db_session, admin, make_product):
    product = make_product()
    cart = Cart(user_id=admin.id)
    db_session.add(cart)
    db_session.flush()
    db_session.add(CartItem(cart_id=cart.id, product_id=product.id, quantity=0))

    with pytest.raises(IntegrityError, match="ck_cart_items_quantity_positive"):
        db_session.flush()
