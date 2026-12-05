import argparse
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

from main import format_cents, main, parse_amount


class MainTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "expenses.json"

    def run_cli(self, *args):
        """Run main with the given arguments; return (status, stdout, stderr)."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = main(list(args), path=self.path)
        return status, out.getvalue(), err.getvalue()

    def run_cli_expecting_usage_error(self, *args):
        """argparse rejects the arguments: it exits with status 2; return stderr."""
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            with self.assertRaises(SystemExit) as raised:
                main(list(args), path=self.path)
        self.assertEqual(raised.exception.code, 2)
        return err.getvalue()

    # The README example

    def test_readme_example(self):
        today = date.today()
        steps = [
            (["add", "--description", "Lunch", "--amount", "20"], "Expense added successfully (ID: 1)\n"),
            (["add", "--description", "Dinner", "--amount", "10"], "Expense added successfully (ID: 2)\n"),
            (
                ["list"],
                "ID  Date        Description  Amount    Category\n"
                f"1   {today:%Y-%m-%d}  Lunch        $20       -\n"
                f"2   {today:%Y-%m-%d}  Dinner       $10       -\n",
            ),
            (["summary"], "Total expenses: $30\n"),
            (["delete", "--id", "2"], "Expense deleted successfully\n"),
            (["summary"], "Total expenses: $20\n"),
            (["summary", "--month", str(today.month)], f"Total expenses for {today:%B}: $20\n"),
        ]
        for args, expected in steps:
            with self.subTest(args=args):
                self.assertEqual(self.run_cli(*args), (0, expected, ""))

    # Commands

    def test_list_without_expenses(self):
        self.assertEqual(self.run_cli("list"), (0, "No expenses found.\n", ""))

    def test_list_columns_stay_aligned_with_a_long_description(self):
        self.run_cli("add", "--description", "Team dinner with clients", "--amount", "135.50")
        self.run_cli("add", "--description", "Taxi", "--amount", "8")

        _, out, _ = self.run_cli("list")
        header, *rows = out.splitlines()
        amount_column = header.index("Amount")
        self.assertEqual([row.index("$") for row in rows], [amount_column, amount_column])

    def test_update_changes_the_amount(self):
        self.run_cli("add", "--description", "Lunch", "--amount", "20")

        status, out, _ = self.run_cli("update", "--id", "1", "--amount", "12.50")
        self.assertEqual((status, out), (0, "Expense updated successfully (ID: 1)\n"))
        self.assertEqual(self.run_cli("summary")[1], "Total expenses: $12.50\n")

    # Category

    def add_lunch_and_gift(self):
        """Lunch ($20, food) and Gift ($30, no category)."""
        self.run_cli("add", "--description", "Lunch", "--amount", "20", "--category", "Food")
        self.run_cli("add", "--description", "Gift", "--amount", "30")

    def test_list_shows_category_or_dash_in_its_column(self):
        self.add_lunch_and_gift()

        _, out, _ = self.run_cli("list")
        header, lunch, gift = out.splitlines()
        category_column = header.index("Category")
        self.assertEqual(lunch[category_column:], "food")
        self.assertEqual(gift[category_column:], "-")

    def test_list_filters_by_category(self):
        self.add_lunch_and_gift()

        _, out, _ = self.run_cli("list", "--category", "FOOD")
        self.assertEqual([line.split()[0] for line in out.splitlines()[1:]], ["1"])
        self.assertEqual(self.run_cli("list", "--category", "clothes"), (0, "No expenses found.\n", ""))

    def test_update_changes_the_category(self):
        self.add_lunch_and_gift()

        self.assertEqual(self.run_cli("update", "--id", "2", "--category", "other")[0], 0)
        _, out, _ = self.run_cli("list", "--category", "other")
        self.assertIn("Gift", out)

    def test_summary_by_category(self):
        self.add_lunch_and_gift()
        month = date.today().strftime("%B")

        self.assertEqual(self.run_cli("summary", "--category", "food"), (0, "Total expenses for Food: $20\n", ""))
        self.assertEqual(
            self.run_cli("summary", "--month", str(date.today().month), "--category", "food"),
            (0, f"Total expenses for Food in {month}: $20\n", ""),
        )

    # Export

    def test_export_writes_the_expenses_of_a_category(self):
        self.add_lunch_and_gift()
        csv_path = self.path.with_name("food.csv")

        status, out, _ = self.run_cli("export", "--file", str(csv_path), "--category", "food")
        self.assertEqual((status, out), (0, f"Exported 1 expense to {csv_path}\n"))
        self.assertEqual(csv_path.read_text().splitlines()[1:], [f"1,{date.today():%Y-%m-%d},Lunch,food,20.00"])

    def test_export_refuses_an_existing_file(self):
        csv_path = self.path.with_name("old.csv")
        csv_path.write_text("keep me")

        status, out, err = self.run_cli("export", "--file", str(csv_path))
        self.assertEqual((status, out), (1, ""))
        self.assertRegex(err, "^Error: .*exists")
        self.assertEqual(csv_path.read_text(), "keep me")

    def test_export_to_a_missing_folder_is_an_error(self):
        status, _, err = self.run_cli("export", "--file", str(self.path.with_name("missing") / "x.csv"))
        self.assertEqual(status, 1)
        self.assertTrue(err.startswith("Error: "))

    # Errors

    def test_errors_go_to_stderr_with_status_1(self):
        self.run_cli("add", "--description", "Lunch", "--amount", "20")
        cases = [
            (["delete", "--id", "99"], "Expense 99 does not exist"),
            (["update", "--id", "99", "--amount", "5"], "Expense 99 does not exist"),
            (["update", "--id", "1"], "Nothing to update"),
            (["add", "--description", "   ", "--amount", "5"], "Invalid description"),
            (["add", "--description", "Taxi", "--amount", "5", "--category", "  "], "Invalid category"),
            (["update", "--id", "1", "--category", ""], "Invalid category"),
            (["add", "--description", "Refund", "--amount", "-5"], "Invalid amount"),
            (["summary", "--month", "13"], "Month must be 1-12"),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                status, out, err = self.run_cli(*args)
                self.assertEqual((status, out), (1, ""))
                self.assertRegex(err, f"^Error: .*{message}")

    def test_corrupt_file_is_an_error(self):
        self.path.write_text("{not json")
        status, _, err = self.run_cli("list")
        self.assertEqual(status, 1)
        self.assertIn("corrupt", err)

    def test_bad_arguments_are_usage_errors_and_save_nothing(self):
        cases = [
            ([], "required"),
            (["add", "--description", "Lunch"], "--amount"),
            (["add", "--description", "Lunch", "--amount", "abc"], "Invalid amount"),
            (["delete", "--id", "x"], "invalid int"),
            (["refund"], "invalid choice"),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                self.assertIn(message, self.run_cli_expecting_usage_error(*args))
        self.assertFalse(self.path.exists())

    # Helpers

    def test_parse_amount_returns_cents(self):
        cases = [("20", 2000), ("20.5", 2050), ("20.50", 2050), ("20.500", 2050), ("0.01", 1), (" 7 ", 700)]
        for text, cents in cases:
            with self.subTest(text=text):
                self.assertEqual(parse_amount(text), cents)

    def test_parse_amount_rejects_bad_text(self):
        for text in ("abc", "", "nan", "inf", "0.001", "1.234"):
            with self.subTest(text=text):
                with self.assertRaises(argparse.ArgumentTypeError):
                    parse_amount(text)

    def test_format_cents(self):
        cases = [(2000, "$20"), (2050, "$20.50"), (2005, "$20.05"), (1, "$0.01"), (0, "$0")]
        for cents, text in cases:
            with self.subTest(cents=cents):
                self.assertEqual(format_cents(cents), text)


if __name__ == "__main__":
    unittest.main()
