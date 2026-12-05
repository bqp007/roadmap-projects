# Expense Tracker CLI

A command-line tool to record expenses and see how much you spend. Built for the [Expense Tracker](https://roadmap.sh/projects/expense-tracker) project on roadmap.sh.

Written in Python using only the standard library, with no external packages.

## Requirements

- Python 3.9 or newer (`python3 --version` to check)

## Usage

From this folder:

```bash
python3 main.py <command> [options]
```

Or add an alias to `~/.zshrc` or `~/.bashrc` so you can run it from anywhere:

```bash
alias expense-tracker='python3 "/full/path/to/ExpenseTracker/main.py"'
```

The examples below use the alias.

## Commands

| Command | What it does |
|---|---|
| `expense-tracker add --description "<text>" --amount <amount> [--category <name>]` | Add an expense dated today |
| `expense-tracker update --id <id> [--description "<text>"] [--amount <amount>] [--category <name>]` | Change an expense's description, amount, category or several of them |
| `expense-tracker delete --id <id>` | Delete an expense |
| `expense-tracker list [--category <name>]` | List all expenses, or only those in one category |
| `expense-tracker summary [--category <name>]` | Show the total of all expenses, or of one category |
| `expense-tracker summary --month <1-12> [--category <name>]` | Show the total for one month of the current year |
| `expense-tracker export --file <path> [--category <name>]` | Save all expenses, or one category, to a new CSV file |

Amounts are in dollars, greater than 0, with at most two decimal places, such as `20` or `10.50`.

Categories are optional. They ignore case and surrounding spaces, so `Food` and `food` are the same category. `list` shows `-` for an expense without one.

Add `-h` to any command for its help, for example `expense-tracker add -h`.

## Example

```text
$ expense-tracker add --description "Lunch" --amount 20 --category Food
Expense added successfully (ID: 1)

$ expense-tracker add --description "Dinner" --amount 10.50 --category food
Expense added successfully (ID: 2)

$ expense-tracker add --description "Gift" --amount 30
Expense added successfully (ID: 3)

$ expense-tracker list
ID  Date        Description  Amount    Category
1   2026-12-05  Lunch        $20       food
2   2026-12-05  Dinner       $10.50    food
3   2026-12-05  Gift         $30       -

$ expense-tracker list --category food
ID  Date        Description  Amount    Category
1   2026-12-05  Lunch        $20       food
2   2026-12-05  Dinner       $10.50    food

$ expense-tracker summary
Total expenses: $60.50

$ expense-tracker summary --category food
Total expenses for Food: $30.50

$ expense-tracker update --id 3 --category presents
Expense updated successfully (ID: 3)

$ expense-tracker summary --month 12
Total expenses for December: $60.50

$ expense-tracker delete --id 2
Expense deleted successfully

$ expense-tracker summary
Total expenses: $50
```

## Export to CSV

```text
$ expense-tracker export --file expenses.csv
Exported 2 expenses to expenses.csv

$ cat expenses.csv
id,date,description,category,amount
1,2026-12-05,Lunch,food,20.00
3,2026-12-05,Gift,presents,30.00
```

A relative path is saved in the folder you run the command from. Amounts are plain numbers in dollars, so spreadsheets can add them up, and an expense without a category has an empty cell.

`export` never overwrites a file. If the file already exists, it stops with `Error: expenses.csv already exists.`; choose another name or move the old file.

## Errors

Invalid input prints a one-line message starting with `Error:` to stderr and exits with status 1. Nothing is saved.

```text
$ expense-tracker delete --id 99
Error: Expense 99 does not exist.

$ expense-tracker update --id 1
Error: Nothing to update.

$ expense-tracker summary --month 13
Error: Month must be 1-12.

$ expense-tracker add --description "Taxi" --amount 8 --category " "
Error: Invalid category.
```

Missing or malformed options, such as `--amount abc`, print the command's usage and exit with status 2.

## Data file

Expenses are saved to `expenses.json` in the same folder as `main.py`, so every run uses the same file wherever you start it from. The file is created on the first `add`.

```json
[
  {
    "id": 1,
    "description": "Lunch",
    "amount_cents": 2000,
    "category": "food",
    "createdAt": "2026-12-05T10:44:14.560724",
    "updatedAt": "2026-12-05T10:44:14.560724"
  }
]
```

Amounts are stored in cents, to avoid rounding errors. `category` is stored in lowercase, and is `null` for an expense without one; files saved before categories existed still load. New expenses get the highest existing ID plus one.

If the file is not valid, every command stops with an `Error:` message and the file is left unchanged, so your data is not lost.

## Project structure

```text
main.py                 Command-line entry point: parses arguments and prints results
expense_board.py        ExpenseBoard: loads and saves expenses.json, adds, updates, deletes and totals expenses
expense.py              Expense: one expense and its conversion to and from JSON
export.py               write_csv: saves expenses to a CSV file
test_expense_board.py   Tests for ExpenseBoard
test_export.py          Tests for write_csv
test_main.py            Tests for the command-line interface
```

Run the tests from this folder:

```bash
python3 -m unittest -v
```

## Possible additions

This optional feature from the brief is not built yet:

- A monthly budget with a warning when it is exceeded
