from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path

from expense import Expense

FIELDNAMES = ["id", "date", "description", "category", "amount"]


def _format_amount(cents: int) -> str:
    dollars, rest = divmod(cents, 100)
    return f"{dollars}.{rest:02d}"


def write_csv(expenses: Iterable[Expense], path: str | Path) -> int:
    rows = [
        {
            "id": expense.id,
            "date": expense.createdAt.strftime("%Y-%m-%d"),
            "description": expense.description,
            "category": expense.category or "",
            "amount": _format_amount(expense.amount_cents),
        }
        for expense in expenses
    ]

    with open(path, "x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    return len(rows)
