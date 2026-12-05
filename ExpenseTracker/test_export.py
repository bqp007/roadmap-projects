import csv
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from expense import Expense
from export import write_csv


def expense(id, description, amount_cents, category=None):
    item = Expense(id, description, amount_cents, category)
    item.createdAt = datetime(2026, 12, 5, 12, 0)
    return item


class WriteCsvTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "expenses.csv"

    def read_rows(self):
        with open(self.path, newline="", encoding="utf-8") as f:
            return list(csv.reader(f))

    def test_writes_a_header_and_one_row_per_expense(self):
        count = write_csv([expense(1, "Lunch", 2000, "food"), expense(2, "Gift", 3005)], self.path)

        self.assertEqual(count, 2)
        self.assertEqual(
            self.read_rows(),
            [
                ["id", "date", "description", "category", "amount"],
                ["1", "2026-12-05", "Lunch", "food", "20.00"],
                ["2", "2026-12-05", "Gift", "", "30.05"],
            ],
        )

    def test_no_expenses_writes_only_the_header(self):
        self.assertEqual(write_csv([], self.path), 0)
        self.assertEqual(self.read_rows(), [["id", "date", "description", "category", "amount"]])

    def test_commas_quotes_and_accents_survive(self):
        description = 'Dinner, "the good one" at Café'
        write_csv([expense(1, description, 100)], self.path)
        self.assertEqual(self.read_rows()[1][2], description)

    def test_existing_file_is_never_overwritten(self):
        self.path.write_text("keep me")
        with self.assertRaises(FileExistsError):
            write_csv([expense(1, "Lunch", 2000)], self.path)
        self.assertEqual(self.path.read_text(), "keep me")

    def test_accepts_a_path_as_text(self):
        write_csv([expense(1, "Lunch", 2000)], str(self.path))
        self.assertEqual(len(self.read_rows()), 2)


if __name__ == "__main__":
    unittest.main()
