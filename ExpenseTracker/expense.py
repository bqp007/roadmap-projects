from __future__ import annotations

from datetime import datetime


class Expense:
    def __init__(self, id: int, description: str, amount_cents: int, category: str | None = None):
        self.id = id
        self.description = description
        self.amount_cents = amount_cents
        self.category = category
        now = datetime.now()
        self.createdAt = now
        self.updatedAt = now

    def _to_dict(self) -> dict:
        return {
            "id": self.id,
            "description": self.description,
            "amount_cents": self.amount_cents,
            "category": self.category,
            "createdAt": self.createdAt.isoformat(),
            "updatedAt": self.updatedAt.isoformat(),
        }

    @classmethod
    def _from_dict(cls, data: dict) -> "Expense":
        expense = cls(
            data["id"],
            data["description"],
            data["amount_cents"],
            data.get("category"),
        )
        expense.createdAt = datetime.fromisoformat(data["createdAt"])
        expense.updatedAt = datetime.fromisoformat(data["updatedAt"])

        return expense

    def update(self, description: str | None = None, category: str | None = None, amount_cents: int | None = None):
        if description is not None:
            self.description = description
        if category is not None:
            self.category = category
        if amount_cents is not None:
            self.amount_cents = amount_cents
        self.updatedAt = datetime.now()
