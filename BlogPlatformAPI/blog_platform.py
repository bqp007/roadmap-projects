from __future__ import annotations

import json
from pathlib import Path

from blog import Blog


class BlogPlatformError(Exception):
    pass


class BlogNotFoundError(BlogPlatformError):
    pass


class BlogPlatform:
    def __init__(self, storage_path: str | Path = "blogs.json"):
        self.blogs = []
        # Kept in the file and never lowered, so a deleted post's id is never given out again.
        self.next_id = 1
        self.storage_path = Path(storage_path)
        self._load()

    def _load(self) -> None:
        if not self.storage_path.exists():
            return

        try:
            with self.storage_path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict) or not isinstance(data["posts"], list):
                raise ValueError("expected an object with a list of posts")
            next_id = data["next_id"]
            if isinstance(next_id, bool) or not isinstance(next_id, int):
                raise ValueError("next_id must be an integer")
            blogs = [Blog._from_dict(item) for item in data["posts"]]
            if any(blog.id >= next_id for blog in blogs):
                raise ValueError("next_id must be greater than every post id")
            self.blogs = blogs
            self.next_id = next_id

        except (KeyError, TypeError, ValueError) as e:
            raise BlogPlatformError(f"{self.storage_path} is corrupt. Nothing has been changed.") from e

    def _save(self) -> None:
        payload = {"next_id": self.next_id, "posts": [blog._to_dict() for blog in self.blogs]}
        with self.storage_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    def create(self, title: str, content: str, category: str | None = None, tags: list[str] | None = None) -> Blog:
        blog = Blog(self.next_id, title, content, category)
        self.next_id += 1
        blog.tags = list(tags) if tags else []
        self.blogs.append(blog)
        self._save()

        return blog

    def get_blog(self, id: int) -> Blog:
        for blog in self.blogs:
            if blog.id == id:
                return blog

        raise BlogNotFoundError(f"Blog {id} does not exist.")

    def update(
        self,
        id: int,
        title: str,
        content: str,
        category: str | None = None,
        tags: list[str] | None = None,
    ) -> Blog:
        blog = self.get_blog(id)
        blog.replace(title=title, content=content, category=category, tags=tags)
        self._save()

        return blog

    def delete(self, id: int):
        blog = self.get_blog(id)
        self.blogs.remove(blog)
        self._save()

    def list_all(self, term: str | None = None, category: str | None = None) -> list[Blog]:
        term = term.lower() if term else None
        category = _normalize_category(category)
        return [
            blog
            for blog in self.blogs
            if (
                term is None
                or any(term in (field or "").lower() for field in (blog.title, blog.content, blog.category))
            )
            and (category is None or _normalize_category(blog.category) == category)
        ]


def _normalize_category(category: str | None) -> str | None:
    return None if category is None else category.strip().lower()
