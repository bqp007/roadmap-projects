import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from expense_board import ExpenseBoard


class ExpenseBoardTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "expenses.json"

    def write_rows(self, rows):
        """Write expenses with fixed dates straight to the file."""
        self.path.write_text(json.dumps(rows))

    def row(self, id, amount_cents, created="2025-08-06T10:00:00", category=None):
        """A saved expense. Without a category, the row has no "category" key, like files saved before categories."""
        row = {
            "id": id,
            "description": f"Item {id}",
            "amount_cents": amount_cents,
            "createdAt": created,
            "updatedAt": created,
        }
        if category is not None:
            row["category"] = category
        return row

    # Persistence

    def test_added_expense_survives_reload(self):
        ExpenseBoard(self.path).add("Lunch", 2000)
        [expense] = ExpenseBoard(self.path).list_all()
        self.assertEqual((expense.id, expense.description, expense.amount_cents), (1, "Lunch", 2000))

    def test_loaded_expense_keeps_its_dates(self):
        self.write_rows([self.row(1, 500, created="2025-08-06T10:00:00")])
        [expense] = ExpenseBoard(self.path).list_all()
        self.assertEqual(expense.createdAt, datetime(2025, 8, 6, 10, 0))
        self.assertEqual(expense.updatedAt, datetime(2025, 8, 6, 10, 0))

    def test_update_and_delete_are_saved(self):
        self.write_rows([self.row(1, 500), self.row(2, 700)])
        board = ExpenseBoard(self.path)
        board.update(1, description="Taxi")
        board.delete(2)

        [expense] = ExpenseBoard(self.path).list_all()
        self.assertEqual((expense.id, expense.description), (1, "Taxi"))

    # IDs

    def test_next_id_follows_the_highest_id(self):
        self.write_rows([self.row(1, 500), self.row(9, 700)])
        self.assertEqual(ExpenseBoard(self.path).add("Lunch", 2000).id, 10)

    # Validation

    def test_bad_amounts_are_rejected_and_nothing_is_saved(self):
        board = ExpenseBoard(self.path)
        for amount in (0, -5):
            with self.subTest(amount=amount):
                with self.assertRaisesRegex(ValueError, "Invalid amount"):
                    board.add("Lunch", amount)
        self.assertFalse(self.path.exists())

    def test_amounts_of_the_wrong_type_are_rejected(self):
        board = ExpenseBoard(self.path)
        for amount in (1.5, True, "20"):
            with self.subTest(amount=amount):
                with self.assertRaisesRegex(ValueError, "Invalid amount"):
                    board.add("Lunch", amount)  # pyright: ignore[reportArgumentType]  # wrong types on purpose
        self.assertFalse(self.path.exists())

    def test_blank_descriptions_are_rejected(self):
        self.write_rows([self.row(1, 500)])
        before = self.path.read_text()
        board = ExpenseBoard(self.path)
        for description in ("", "   "):
            with self.subTest(description=description):
                with self.assertRaisesRegex(ValueError, "Invalid description"):
                    board.add(description, 500)
                with self.assertRaisesRegex(ValueError, "Invalid description"):
                    board.update(1, description=description)
        self.assertEqual(self.path.read_text(), before)

    def test_add_requires_description_and_amount(self):
        board = ExpenseBoard(self.path)
        with self.assertRaisesRegex(ValueError, "required"):
            board.add(None, 500)  # pyright: ignore[reportArgumentType]  # missing value on purpose
        with self.assertRaisesRegex(ValueError, "required"):
            board.add("Lunch", None)  # pyright: ignore[reportArgumentType]  # missing value on purpose

    def test_update_without_changes_is_rejected(self):
        self.write_rows([self.row(1, 500)])
        with self.assertRaisesRegex(ValueError, "Nothing to update"):
            ExpenseBoard(self.path).update(1)

    def test_missing_id_is_rejected(self):
        self.write_rows([self.row(1, 500)])
        board = ExpenseBoard(self.path)
        with self.assertRaisesRegex(ValueError, "Expense 99 does not exist"):
            board.update(99, description="Taxi")
        with self.assertRaisesRegex(ValueError, "Expense 99 does not exist"):
            board.delete(99)
        self.assertEqual(len(ExpenseBoard(self.path).list_all()), 1)

    # Update

    def test_update_changes_only_the_given_field(self):
        self.write_rows([self.row(1, 500), self.row(2, 700)])
        board = ExpenseBoard(self.path)
        board.update(1, amount_cents=900)
        board.update(2, description="Taxi")

        first, second = ExpenseBoard(self.path).list_all()
        self.assertEqual((first.description, first.amount_cents), ("Item 1", 900))
        self.assertEqual((second.description, second.amount_cents), ("Taxi", 700))

    def test_update_changes_updated_at_but_not_created_at(self):
        self.write_rows([self.row(1, 500, created="2025-08-06T10:00:00")])
        ExpenseBoard(self.path).update(1, amount_cents=900)

        [expense] = ExpenseBoard(self.path).list_all()
        self.assertEqual(expense.createdAt, datetime(2025, 8, 6, 10, 0))
        self.assertGreater(expense.updatedAt, expense.createdAt)

    # Summary

    def test_summary_of_no_expenses_is_zero(self):
        self.assertEqual(ExpenseBoard(self.path).summary(), 0)

    def test_summary_adds_up_every_expense(self):
        self.write_rows([self.row(1, 500), self.row(2, 700, created="2024-01-01T09:00:00")])
        self.assertEqual(ExpenseBoard(self.path).summary(), 1200)

    def test_summary_for_a_month_counts_only_that_month_and_year(self):
        self.write_rows(
            [
                self.row(1, 100, created="2025-07-31T23:59:59"),
                self.row(2, 200, created="2025-08-01T00:00:00"),
                self.row(3, 300, created="2025-08-31T12:00:00"),
                self.row(4, 400, created="2024-08-15T12:00:00"),
            ]
        )
        self.assertEqual(ExpenseBoard(self.path).summary(8, 2025), 500)

    def test_summary_for_a_month_defaults_to_the_current_year(self):
        today = date.today()
        last_year = today.replace(year=today.year - 1, day=1)
        self.write_rows(
            [
                self.row(1, 2000, created=f"{today.isoformat()}T12:00:00"),
                self.row(2, 700, created=f"{last_year.isoformat()}T12:00:00"),
            ]
        )
        self.assertEqual(ExpenseBoard(self.path).summary(today.month), 2000)

    def test_summary_rejects_bad_month_or_year_alone(self):
        board = ExpenseBoard(self.path)
        for month in (0, 13):
            with self.subTest(month=month):
                with self.assertRaisesRegex(ValueError, "Month must be 1-12"):
                    board.summary(month, 2025)
        with self.assertRaisesRegex(ValueError, "Year needs a month"):
            board.summary(year=2025)

    # Category

    def write_categorized_rows(self):
        self.write_rows(
            [
                self.row(1, 100, category="food"),
                self.row(2, 200, category="transport"),
                self.row(3, 400),
                self.row(4, 800, category="food", created="2025-09-01T12:00:00"),
            ]
        )

    def test_old_row_without_category_loads_as_none(self):
        self.write_rows([self.row(1, 500)])
        [expense] = ExpenseBoard(self.path).list_all()
        self.assertIsNone(expense.category)

    def test_category_is_optional_when_adding(self):
        board = ExpenseBoard(self.path)
        board.add("Lunch", 2000, category="food")
        board.add("Gift", 3000)

        lunch, gift = ExpenseBoard(self.path).list_all()
        self.assertEqual((lunch.category, gift.category), ("food", None))

    def test_list_without_category_returns_every_expense(self):
        self.write_categorized_rows()
        self.assertEqual([e.id for e in ExpenseBoard(self.path).list_all()], [1, 2, 3, 4])

    def test_list_with_category_returns_only_that_category(self):
        self.write_categorized_rows()
        board = ExpenseBoard(self.path)
        self.assertEqual([e.id for e in board.list_all(category="food")], [1, 4])
        self.assertEqual(board.list_all(category="clothes"), [])

    def test_update_only_the_category(self):
        self.write_rows([self.row(1, 500)])
        ExpenseBoard(self.path).update(1, category="food")

        [expense] = ExpenseBoard(self.path).list_all()
        self.assertEqual((expense.description, expense.amount_cents, expense.category), ("Item 1", 500, "food"))

    def test_update_without_category_keeps_it(self):
        self.write_rows([self.row(1, 500, category="food")])
        ExpenseBoard(self.path).update(1, amount_cents=900)
        self.assertEqual(ExpenseBoard(self.path).list_all()[0].category, "food")

    def test_blank_category_is_rejected(self):
        self.write_rows([self.row(1, 500)])
        before = self.path.read_text()
        board = ExpenseBoard(self.path)
        for category in ("", "   "):
            with self.subTest(category=category):
                with self.assertRaisesRegex(ValueError, "Invalid category"):
                    board.add("Lunch", 500, category=category)
                with self.assertRaisesRegex(ValueError, "Invalid category"):
                    board.update(1, category=category)
        self.assertEqual(self.path.read_text(), before)

    def test_summary_by_category(self):
        self.write_categorized_rows()
        board = ExpenseBoard(self.path)
        self.assertEqual(board.summary(), 1500)
        self.assertEqual(board.summary(category="food"), 900)
        self.assertEqual(board.summary(8, 2025, category="food"), 100)
        self.assertEqual(board.summary(8, 2025), 700)

    def test_summary_category_ignores_case_and_surrounding_spaces(self):
        self.write_categorized_rows()
        board = ExpenseBoard(self.path)
        self.assertEqual(board.summary(category=" Food "), 900)
        self.assertEqual(board.summary(8, 2025, category="FOOD"), 100)

    def test_category_ignores_case_and_surrounding_spaces(self):
        # Decision from the plan: "Food", "food " and "food" are one category. Delete this test if you drop it.
        board = ExpenseBoard(self.path)
        board.add("Lunch", 2000, category=" Food ")
        self.assertEqual(board.list_all()[0].category, "food")
        self.assertEqual(len(board.list_all(category="FOOD")), 1)

    # Corrupt file

    def test_corrupt_file_is_reported_and_left_untouched(self):
        for content in ("{not json", "{}", "[1]", '[{"id": 1}]'):
            with self.subTest(content=content):
                self.path.write_text(content)
                with self.assertRaisesRegex(ValueError, "corrupt"):
                    ExpenseBoard(self.path)
                self.assertEqual(self.path.read_text(), content)


if __name__ == "__main__":
    unittest.main()
