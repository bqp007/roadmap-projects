import pytest

from app.models.category import Category


def names(response):
    assert response.status_code == 200, response.json()

    return [product["name"] for product in response.json()["data"]]


def test_q_matches_name_or_description_ignoring_case(client, make_product):
    make_product(name="Classic T-Shirt")
    make_product(name="Polo", description="A smart cotton shirt")
    make_product(name="Jeans")

    response = client.get("/products", params={"q": "SHIRT", "sort": "name"})

    assert names(response) == ["Classic T-Shirt", "Polo"]


def test_q_treats_percent_and_underscore_as_plain_characters(client, make_product):
    make_product(name="50% off socks")
    make_product(name="Plain socks")
    make_product(name="snake_case mug")
    make_product(name="snakeXcase mug")

    assert names(client.get("/products", params={"q": "%"})) == ["50% off socks"]
    assert names(client.get("/products", params={"q": "e_c"})) == ["snake_case mug"]


def test_category_filters_by_slug(client, db_session, make_product, category):
    women = Category(name="Women", slug="women")
    db_session.add(women)
    db_session.commit()
    make_product(name="Shirt", category_id=category.id)
    make_product(name="Dress", category_id=women.id)
    make_product(name="Mug")

    assert names(client.get("/products", params={"category": "women"})) == ["Dress"]
    assert names(client.get("/products", params={"category": "nope"})) == []


def test_price_range_includes_both_ends(client, make_product):
    for price in (999, 1000, 3000, 5000, 5001):
        make_product(name=f"P{price}", price_cents=price)

    response = client.get(
        "/products", params={"min_price": 1000, "max_price": 5000, "sort": "price_asc"}
    )

    assert names(response) == ["P1000", "P3000", "P5000"]


@pytest.mark.parametrize(
    ("sort", "expected"),
    [
        ("price_asc", ["Cheap", "Mid", "Pricey"]),
        ("price_desc", ["Pricey", "Mid", "Cheap"]),
        ("name", ["Cheap", "Mid", "Pricey"]),
        ("newest", ["Cheap", "Pricey", "Mid"]),
    ],
)
def test_sort(client, make_product, sort, expected):
    make_product(name="Mid", price_cents=2000)
    make_product(name="Pricey", price_cents=3000)
    make_product(name="Cheap", price_cents=1000)

    assert names(client.get("/products", params={"sort": sort})) == expected


def test_pages_split_the_results_and_total_counts_all_matches(client, make_product):
    for n in range(1, 6):
        make_product(name=f"Item {n}", price_cents=n * 100)

    response = client.get("/products", params={"sort": "price_asc", "limit": 2, "page": 2})

    assert names(response) == ["Item 3", "Item 4"]
    assert response.json()["total"] == 5
    assert names(client.get("/products", params={"limit": 2, "page": 4})) == []


@pytest.mark.parametrize(
    "params",
    [
        {"sort": "random"},
        {"limit": 101},
        {"limit": 0},
        {"page": 0},
        {"page": 10**18},  # OFFSET would overflow a PostgreSQL bigint
        {"min_price": -1},
        {"max_price": 99_999_999_999},
        {"min_price": 5000, "max_price": 1000},
        {"q": "x" * 101},
        {"colour": "red"},
    ],
    ids=[
        "unknown-sort",
        "limit-over-100",
        "limit-zero",
        "page-zero",
        "huge-page",
        "negative-price",
        "huge-price",
        "min-above-max",
        "long-q",
        "unknown-param",
    ],
)
def test_bad_search_parameters_are_a_422(client, params):
    response = client.get("/products", params=params)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
