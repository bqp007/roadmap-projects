from __future__ import annotations

import datetime
import json
from pathlib import Path

from expense import Expense


class ExpenseBoard:
    def __init__(self, storage_path: str | Path = "expenses.json"):
        self.expenses = []
        self.storage_path = Path(storage_path)
        self._load()

    def _load(self) -> None:
        if not self.storage_path.exists():
            return

        try:
            with self.storage_path.open("r", encoding="utf-8") as f:
                expense_data = json.load(f)
                if not isinstance(expense_data, list):
                    raise ValueError("expected a list")
            self.expenses = [Expense._from_dict(item) for item in expense_data]

        except (KeyError, TypeError, ValueError):
            raise ValueError(f"{self.storage_path} is corrupt. Nothing has been changed.")

    def _save(self) -> None:
        payload = [exp._to_dict() for exp in self.expenses]
        with self.storage_path.open("w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)

    def add(self, description: str, amount_cents: int, category: str | None = None):
        if description is None or amount_cents is None:
            raise ValueError("Description and amount are required.")
        _validate_expense(description, amount_cents, category)
        category = _normalize_category(category)
        id = max((e.id for e in self.expenses), default=0) + 1
        expense = Expense(id=id, description=description, amount_cents=amount_cents, category=category)
        self.expenses.append(expense)
        self._save()
        return expense

    def _get_expense(self, id: int):
        for exp in self.expenses:
            if exp.id == id:
                return exp

        raise ValueError(f"Expense {id} does not exist.")

    def update(
        self, id: int, description: str | None = None, amount_cents: int | None = None, category: str | None = None
    ):

        expense = self._get_expense(id)
        _validate_expense(description, amount_cents, category)
        category = _normalize_category(category)
        expense.update(description=description, amount_cents=amount_cents, category=category)
        self._save()

    def delete(self, id: int):
        expense = self._get_expense(id)
        self.expenses.remove(expense)
        self._save()

    def list_all(self, category: str | None = None):
        return [exp for exp in self.expenses if category is None or exp.category == _normalize_category(category)]

    def summary(self, month: int | None = None, year: int | None = None, category: str | None = None) -> int:
        expenses = self.list_all(category)
        if month is None:
            if year is not None:
                raise ValueError("Year needs a month.")
            return sum(e.amount_cents for e in expenses)
        if not 1 <= month <= 12:
            raise ValueError("Month must be 1-12.")
        if year is None:
            year = datetime.datetime.now().year

        return sum(e.amount_cents for e in expenses if e.createdAt.year == year and e.createdAt.month == month)


# Helper function
def _validate_expense(description: str | None = None, amount_cents: int | None = None, category: str | None = None):
    if description is None and amount_cents is None and category is None:
        raise ValueError("Nothing to update.")
    if description is not None and not description.strip():
        raise ValueError("Invalid description.")
    if amount_cents is not None and (
        isinstance(amount_cents, bool) or not isinstance(amount_cents, int) or amount_cents <= 0
    ):
        raise ValueError("Invalid amount.")
    if category is not None and not category.strip():
        raise ValueError("Invalid category.")


def _normalize_category(category: str | None) -> str | None:
    return None if category is None else category.strip().lower()
