from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints

from blog_platform import BlogNotFoundError, BlogPlatform, BlogPlatformError

NonBlank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class PostIn(BaseModel):
    title: NonBlank
    content: NonBlank
    category: str | None = None
    tags: list[str] = []


app = FastAPI()

STORE = BlogPlatform(Path(__file__).parent / "blogs.json")


def get_store() -> BlogPlatform:
    return STORE


@app.post("/posts", status_code=201)
def create_post(post: PostIn, store: BlogPlatform = Depends(get_store)):
    blog = store.create(post.title, post.content, post.category, post.tags)

    return blog._to_dict()


@app.get("/posts")
def list_posts(term: str | None = None, store: BlogPlatform = Depends(get_store)):
    return [blog._to_dict() for blog in store.list_all(term=term)]


@app.get("/posts/{id}")
def get_post(id: int, store: BlogPlatform = Depends(get_store)):
    return store.get_blog(id)._to_dict()


@app.put("/posts/{id}")
def replace_post(id: int, post: PostIn, store: BlogPlatform = Depends(get_store)):
    return store.update(id, post.title, post.content, post.category, post.tags)._to_dict()


@app.delete("/posts/{id}", status_code=204)
def delete_post(id: int, store: BlogPlatform = Depends(get_store)):
    store.delete(id)


@app.exception_handler(BlogNotFoundError)
def not_found(request: Request, exc: BlogNotFoundError):
    return JSONResponse(status_code=404, content={"error": str(exc)})


@app.exception_handler(RequestValidationError)
def invalid_request(request: Request, exc: RequestValidationError):
    error = exc.errors()[0]
    field = ".".join(str(part) for part in error["loc"])  # e.g. "body.title"
    return JSONResponse(status_code=400, content={"error": f"{field}: {error['msg']}"})


@app.exception_handler(BlogPlatformError)
def corrupt_blogs(request: Request, exc: BlogPlatformError):
    return JSONResponse(status_code=500, content={"error": str(exc)})
