import pytest

NEW_PRODUCT = {"name": "Classic Tee", "price_cents": 1999, "stock": 10}


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/admin/products"),
        ("POST", "/admin/products"),
        ("PATCH", "/admin/products/1"),
        ("DELETE", "/admin/products/1"),
    ],
)
def test_customers_cannot_use_admin_product_routes(client, customer_headers, method, path):
    response = client.request(method, path, headers=customer_headers, json=NEW_PRODUCT)

    assert response.status_code == 403


def test_admin_creates_product(client, admin_headers, category):
    response = client.post(
        "/admin/products", headers=admin_headers, json={**NEW_PRODUCT, "category_id": category.id}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Classic Tee"
    assert body["category_id"] == category.id
    assert body["is_active"] is True
    assert client.get(f"/products/{body['id']}").status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"price_cents": -1},
        {"price_cents": 3_000_000_000},  # larger than a PostgreSQL integer can hold
        {"stock": -5},
        {"name": "   "},
        {"currency": "eur"},  # not a field the API accepts
        {"category_id": 999_999},
        {"category_id": 99_999_999_999},  # larger than a PostgreSQL integer
        {"image_url": "https://example.com/" + "a" * 2029},  # 2049 chars, column holds 2048
        {"image_url": "https://example.com/" + "ü" * 400},  # grows to 2420 chars once encoded
    ],
    ids=[
        "negative-price",
        "huge-price",
        "negative-stock",
        "blank-name",
        "unknown-field",
        "unknown-category",
        "huge-category-id",
        "image-url-too-long",
        "image-url-too-long-after-encoding",
    ],
)
def test_create_rejects_invalid_product(client, admin_headers, changes):
    response = client.post(
        "/admin/products", headers=admin_headers, json={**NEW_PRODUCT, **changes}
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_patch_changes_only_the_fields_sent(client, admin_headers, make_product):
    product = make_product(name="Tee", price_cents=1999, stock=7)

    response = client.patch(
        f"/admin/products/{product.id}", headers=admin_headers, json={"price_cents": 1499}
    )

    assert response.status_code == 200
    body = response.json()
    assert body["price_cents"] == 1499
    assert (body["name"], body["stock"]) == ("Tee", 7)


def test_patch_null_clears_category_but_not_name(client, admin_headers, make_product, category):
    product = make_product(category_id=category.id)
    url = f"/admin/products/{product.id}"

    cleared = client.patch(url, headers=admin_headers, json={"category_id": None})
    rejected = client.patch(url, headers=admin_headers, json={"name": None})

    assert cleared.status_code == 200
    assert cleared.json()["category_id"] is None
    assert rejected.status_code == 422


def test_patch_unknown_category_is_a_422(client, admin_headers, make_product):
    product = make_product()

    response = client.patch(
        f"/admin/products/{product.id}", headers=admin_headers, json={"category_id": 999_999}
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_patch_missing_product_returns_404(client, admin_headers):
    response = client.patch("/admin/products/999999", headers=admin_headers, json={"stock": 1})

    assert response.status_code == 404


def test_delete_hides_product_but_keeps_it_for_admins(client, admin_headers, make_product):
    product = make_product()

    response = client.delete(f"/admin/products/{product.id}", headers=admin_headers)

    assert response.status_code == 204
    assert client.get(f"/products/{product.id}").status_code == 404
    admin_list = client.get("/admin/products", headers=admin_headers).json()
    assert [p["is_active"] for p in admin_list if p["id"] == product.id] == [False]
