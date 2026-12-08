# Blogging Platform API

A RESTful web API for a personal blog. It creates, reads, replaces and deletes blog posts, and finds posts by a search term. Posts are stored in a JSON file. Built for the [Blogging Platform API](https://roadmap.sh/projects/blogging-platform-api) project on roadmap.sh.

Written in Python with FastAPI and Pydantic.

**Status:** every part of the brief is built and covered by automated tests.

## Requirements

- Python 3.14 or newer (`python3 --version` to check)
- [uv](https://docs.astral.sh/uv/), which installs the packages and runs the project

## Setup

From this folder, install the packages into a local `.venv`:

```bash
uv sync
```

## Run

```bash
uv run fastapi dev app.py
```

The API is then available at `http://127.0.0.1:8000`, and interactive documentation, where each endpoint can be tried from the browser, at `http://127.0.0.1:8000/docs`. `fastapi dev` restarts the server when a file changes and is meant for local use only.

Posts are saved in `blogs.json` in this folder, as `{"next_id": 3, "posts": [...]}`. The file is created with the first post and is ignored by git. Delete it to start over.

## Scope

The API handles blog posts only. As the brief allows, it has no authentication, no user accounts and no pagination.

## Post

A post is a JSON object with these fields:

| Field | Type | Set by | Meaning |
| --- | --- | --- | --- |
| `id` | integer | server | Identifier of the post, starting at 1 |
| `title` | string | client | Required, not blank |
| `content` | string | client | Required, not blank |
| `category` | string or `null` | client | Optional, `null` when left out |
| `tags` | array of strings | client | Optional, `[]` when left out |
| `createdAt` | string | server | When the post was created, in UTC, such as `2021-09-01T12:00:00Z` |
| `updatedAt` | string | server | When the post was last replaced, in the same format |

Spaces around `title` and `content` are removed before the post is saved.

## Endpoints

| Method and path | What it does | Success |
| --- | --- | --- |
| `POST /posts` | Create a post | 201 Created, with the new post |
| `GET /posts` | List all posts | 200 OK, with an array of posts |
| `GET /posts?term=<text>` | List the posts whose title, content or category contains `<text>` | 200 OK, with an array of posts |
| `GET /posts/<id>` | Get one post | 200 OK, with the post |
| `PUT /posts/<id>` | Replace a post | 200 OK, with the updated post |
| `DELETE /posts/<id>` | Delete a post | 204 No Content, with no body |

`POST` and `PUT` take the same body: `title`, `content`, and optionally `category` and `tags`.

**Search.** The search ignores case and matches any part of the text, so `term=tech` finds a post in the category `Technology`. It does not look at tags. A search that matches nothing returns an empty array.

**Replace.** `PUT` replaces the whole post: a field left out of the body is cleared, not kept. `id` and `createdAt` never change.

**Ids.** Ids are never reused. `blogs.json` keeps the next id to hand out, so after post 2 is deleted the next post is still 3, even after a restart. An old link to a deleted post returns 404 and never shows a different post.

## Example

```text
$ curl -i -X POST http://127.0.0.1:8000/posts \
    -H "Content-Type: application/json" \
    -d '{"title": "My First Blog Post", "content": "This is the content of my first blog post.", "category": "Technology", "tags": ["Tech", "Programming"]}'
HTTP/1.1 201 Created
content-type: application/json

{"id":1,"title":"My First Blog Post","content":"This is the content of my first blog post.","category":"Technology","tags":["Tech","Programming"],"createdAt":"2021-09-01T12:00:00Z","updatedAt":"2021-09-01T12:00:00Z"}

$ curl "http://127.0.0.1:8000/posts?term=tech"
[{"id":1,"title":"My First Blog Post", ...}]

$ curl -i -X DELETE http://127.0.0.1:8000/posts/1
HTTP/1.1 204 No Content
```

The output is shortened here to the status line, the content type and the body.

## Errors

An error is a JSON object with one `error` field. The HTTP status says what went wrong.

| Status | When | Example body |
| --- | --- | --- |
| 400 | The body is not valid JSON, a field is missing, blank or of the wrong type, or the id is not a whole number | `{"error":"body.title: String should have at least 1 character"}` |
| 404 | No post has the given id | `{"error":"Blog 99 does not exist."}` |
| 500 | The posts could not be read or saved | `{"error":"blogs.json is corrupt. Nothing has been changed."}` |

A 400 message starts with where the problem is, such as `body.title` or `path.id`. If several fields are invalid, only the first is reported.

If `blogs.json` is corrupt when the server starts, the server does not start; fix or delete the file. The file counts as corrupt if it is not valid JSON, lacks `next_id` or `posts`, or has a `next_id` that is not above every post id.

## Project structure

```text
app.py            FastAPI app: the routes, the request body model, and the HTTP status for each error
blog_platform.py  Keeps the posts: create, get, replace, delete and search, saved to blogs.json
blog.py           One post, and its conversion to and from JSON
test_app.py       Tests for every endpoint, success and error cases, and for reading blogs.json
pyproject.toml    The packages the project needs; uv.lock pins their versions
```

Run the tests from this folder:

```bash
uv run pytest
```

The tests use a temporary file in place of `blogs.json`, so they never change your posts.
