import pytest
from fastapi.testclient import TestClient

from app import app, get_store
from blog_platform import BlogPlatform, BlogPlatformError

FIRST_POST = {
    "title": "My First Blog Post",
    "content": "This is the content of my first blog post.",
    "category": "Technology",
    "tags": ["Tech", "Programming"],
}


@pytest.fixture
def store(tmp_path):
    """A store backed by a temporary file, so tests never touch blogs.json."""
    return BlogPlatform(tmp_path / "blogs.json")


@pytest.fixture
def client(store):
    app.dependency_overrides[get_store] = lambda: store
    yield TestClient(app)
    app.dependency_overrides.clear()


def create(client, **changes):
    response = client.post("/posts", json={**FIRST_POST, **changes})
    assert response.status_code == 201
    return response.json()


# Create


def test_create_returns_201_with_the_stored_post(client):
    response = client.post("/posts", json=FIRST_POST)

    assert response.status_code == 201
    post = response.json()
    assert post["id"] == 1
    assert {key: post[key] for key in FIRST_POST} == FIRST_POST
    assert post["createdAt"] == post["updatedAt"]
    assert post["createdAt"].endswith("Z")


def test_create_without_category_and_tags_uses_defaults(client):
    post = create(client, category=None, tags=[])

    assert post["category"] is None
    assert post["tags"] == []


def test_create_trims_title_and_content(client):
    post = create(client, title="  Padded  ", content="  Body  ")

    assert post["title"] == "Padded"
    assert post["content"] == "Body"


def test_created_posts_are_saved_to_the_file(client, store):
    create(client)

    reloaded = BlogPlatform(store.storage_path)
    assert [blog._to_dict() for blog in reloaded.blogs] == client.get("/posts").json()


def test_ids_are_not_reused_after_delete(client):
    create(client)
    create(client)
    client.delete("/posts/2")

    assert create(client)["id"] == 3


def test_ids_are_not_reused_after_a_restart(client, store):
    create(client)
    create(client)
    client.delete("/posts/2")

    restarted = BlogPlatform(store.storage_path)
    assert restarted.create("Title", "Content").id == 3


@pytest.mark.parametrize(
    "file_content",
    [
        "[]",
        '{"posts": []}',
        '{"next_id": "2", "posts": []}',
        '{"next_id": 1, "posts": [{"id": 1, "title": "T", "content": "C", "category": null, "tags": [],'
        ' "createdAt": "2021-09-01T12:00:00Z", "updatedAt": "2021-09-01T12:00:00Z"}]}',
    ],
    ids=["old list format", "no next_id", "next_id not an integer", "next_id not above every id"],
)
def test_corrupt_file_is_refused(tmp_path, file_content):
    path = tmp_path / "blogs.json"
    path.write_text(file_content, encoding="utf-8")

    with pytest.raises(BlogPlatformError, match="is corrupt"):
        BlogPlatform(path)


# Read


def test_list_returns_all_posts(client):
    create(client)
    create(client, title="Second")

    response = client.get("/posts")

    assert response.status_code == 200
    assert [post["title"] for post in response.json()] == ["My First Blog Post", "Second"]


def test_list_is_empty_when_there_are_no_posts(client):
    response = client.get("/posts")

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize(
    "term",
    ["first", "CONTENT OF MY", "technology"],
    ids=["title", "content", "category"],
)
def test_search_matches_title_content_or_category_ignoring_case(client, term):
    create(client)
    create(client, title="Other", content="Other text", category="Food", tags=[])

    response = client.get("/posts", params={"term": term})

    assert [post["id"] for post in response.json()] == [1]


def test_search_does_not_look_at_tags(client):
    create(client, tags=["unique-tag"])

    assert client.get("/posts", params={"term": "unique-tag"}).json() == []


def test_get_returns_one_post(client):
    created = create(client)

    response = client.get("/posts/1")

    assert response.status_code == 200
    assert response.json() == created


def test_get_missing_post_returns_404(client):
    response = client.get("/posts/99")

    assert response.status_code == 404
    assert response.json() == {"error": "Blog 99 does not exist."}


# Update


def test_put_replaces_every_field_and_keeps_id_and_created_at(client):
    created = create(client)

    response = client.put("/posts/1", json={"title": "New title", "content": "New content"})

    assert response.status_code == 200
    updated = response.json()
    assert updated["id"] == 1
    assert updated["title"] == "New title"
    assert updated["content"] == "New content"
    # Full replace: fields left out of the body are cleared, not kept.
    assert updated["category"] is None
    assert updated["tags"] == []
    assert updated["createdAt"] == created["createdAt"]
    assert updated["updatedAt"] >= created["updatedAt"]
    assert client.get("/posts/1").json() == updated


def test_put_missing_post_returns_404(client):
    response = client.put("/posts/99", json=FIRST_POST)

    assert response.status_code == 404
    assert response.json() == {"error": "Blog 99 does not exist."}


# Delete


def test_delete_returns_204_and_removes_the_post(client):
    create(client)

    response = client.delete("/posts/1")

    assert response.status_code == 204
    assert response.content == b""
    assert client.get("/posts/1").status_code == 404


def test_delete_missing_post_returns_404(client):
    response = client.delete("/posts/99")

    assert response.status_code == 404
    assert response.json() == {"error": "Blog 99 does not exist."}


# Invalid requests


@pytest.mark.parametrize(
    ("body", "field"),
    [
        ({**FIRST_POST, "title": "   "}, "body.title"),
        ({"title": "Only a title"}, "body.content"),
        ({**FIRST_POST, "tags": "Tech"}, "body.tags"),
        ({**FIRST_POST, "category": 5}, "body.category"),
    ],
    ids=["blank title", "missing content", "tags not a list", "category not a string"],
)
def test_invalid_body_returns_400_naming_the_field(client, body, field):
    for response in (client.post("/posts", json=body), client.put("/posts/1", json=body)):
        assert response.status_code == 400
        assert response.json()["error"].startswith(f"{field}: ")


def test_invalid_json_returns_400(client):
    response = client.post("/posts", content="{not json", headers={"Content-Type": "application/json"})

    assert response.status_code == 400
    assert "error" in response.json()


def test_invalid_body_creates_nothing(client):
    client.post("/posts", json={"title": "No content"})

    assert client.get("/posts").json() == []


def test_non_integer_id_returns_400(client):
    response = client.get("/posts/abc")

    assert response.status_code == 400
    assert response.json()["error"].startswith("path.id: ")


# Storage errors


def test_storage_error_returns_500(client, store, monkeypatch):
    def fail(**kwargs):
        raise BlogPlatformError("blogs.json is corrupt. Nothing has been changed.")

    monkeypatch.setattr(store, "list_all", fail)

    response = client.get("/posts")

    assert response.status_code == 500
    assert response.json() == {"error": "blogs.json is corrupt. Nothing has been changed."}
