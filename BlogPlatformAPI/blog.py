from datetime import datetime, timezone


class Blog:
    def __init__(self, id: int, title: str, content: str, category: str | None = None):
        self.id = id
        self.title = title
        self.content = content
        self.category = category
        self.tags = []
        now = datetime.now(timezone.utc)
        self.createdAt = now
        self.updatedAt = now

    def _to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "content": self.content,
            "category": self.category,
            "tags": list(self.tags),
            "createdAt": self.createdAt.isoformat(timespec="seconds").replace("+00:00", "Z"),
            "updatedAt": self.updatedAt.isoformat(timespec="seconds").replace("+00:00", "Z"),
        }

    @classmethod
    def _from_dict(cls, data: dict) -> "Blog":
        blog = cls(
            int(data["id"]),
            str(data["title"]),
            str(data["content"]),
            data["category"],
        )
        blog.tags = list(data["tags"])
        blog.createdAt = datetime.fromisoformat(data["createdAt"])
        blog.updatedAt = datetime.fromisoformat(data["updatedAt"])

        return blog

    def replace(self, title: str, content: str, category: str | None = None, tags: list[str] | None = None):
        self.title = title
        self.content = content
        self.category = category
        self.tags = list(tags) if tags else []
        self.updatedAt = datetime.now(timezone.utc)
