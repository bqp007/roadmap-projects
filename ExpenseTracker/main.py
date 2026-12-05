import argparse
import calendar
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from expense_board import ExpenseBoard
from export import write_csv

DATA_PATH = Path(__file__).parent / "expenses.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="expense-tracker")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="Add an expense")
    add.add_argument("--description", required=True)
    add.add_argument("--amount", required=True, type=parse_amount)
    add.add_argument("--category")

    update = commands.add_parser("update", help="Change an expense")
    update.add_argument("--id", required=True, type=int)
    update.add_argument("--description")
    update.add_argument("--amount", type=parse_amount)
    update.add_argument("--category")

    delete = commands.add_parser("delete", help="Delete an expense")
    delete.add_argument("--id", required=True, type=int)

    list_parser = commands.add_parser("list", help="List all expenses")
    list_parser.add_argument("--category")

    summary = commands.add_parser("summary", help="Summary of expenses")
    summary.add_argument("--month", type=int)
    summary.add_argument("--category")

    export = commands.add_parser("export", help="Export expenses to a CSV file")
    export.add_argument("--file", required=True)
    export.add_argument("--category")

    return parser


def parse_amount(text: str) -> int:
    try:
        value = Decimal(text.strip())
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError(f"Invalid amount: {text!r}") from exc

    if not value.is_finite():
        raise argparse.ArgumentTypeError(f"Amount must be finite: {text!r}")
    exponent = value.normalize().as_tuple().exponent
    if isinstance(exponent, int) and exponent < -2:
        raise argparse.ArgumentTypeError(f"Amount cannot have more than 2 decimal places: {text!r}")

    return int(value * 100)


def format_cents(cents) -> str:
    dollars, rest = divmod(cents, 100)
    return f"${dollars}" if rest == 0 else f"${dollars}.{rest:02d}"


def main(argv: list[str], path: Path = DATA_PATH) -> int:
    args = build_parser().parse_args(argv)
    try:
        board = ExpenseBoard(path)
        if args.command == "add":
            expense = board.add(args.description, args.amount, args.category)
            print(f"Expense added successfully (ID: {expense.id})")
        elif args.command == "update":
            board.update(args.id, description=args.description, amount_cents=args.amount, category=args.category)
            print(f"Expense updated successfully (ID: {args.id})")
        elif args.command == "delete":
            board.delete(args.id)
            print("Expense deleted successfully")
        elif args.command == "list":
            expenses = board.list_all(args.category)
            if not expenses:
                print("No expenses found.")
            else:
                desc_width = max([len("Description")] + [len(e.description) for e in expenses]) + 2
                print(f"{'ID':<4}{'Date':<12}{'Description':<{desc_width}}{'Amount':<10}Category")
                for e in expenses:
                    amount = format_cents(e.amount_cents)
                    print(
                        f"{e.id:<4}{e.createdAt:%Y-%m-%d}  {e.description:<{desc_width}}{amount:<10}{e.category or '-'}"
                    )
        elif args.command == "summary":
            total = format_cents(board.summary(month=args.month, category=args.category))
            if args.month is None and args.category is None:
                print(f"Total expenses: {total}")
            elif args.month is None:
                print(f"Total expenses for {args.category.capitalize()}: {total}")
            elif args.category is None:
                print(f"Total expenses for {calendar.month_name[args.month]}: {total}")
            else:
                print(f"Total expenses for {args.category.capitalize()} in {calendar.month_name[args.month]}: {total}")

        elif args.command == "export":
            expenses = board.list_all(args.category)
            write_csv(expenses, args.file)
            n = len(expenses)
            print(f"Exported {n} expense{'s' if n != 1 else ''} to {args.file}")

        return 0

    except FileExistsError:
        print(f"Error: {args.file} already exists.", file=sys.stderr)
        return 1
    except (ValueError, OSError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
