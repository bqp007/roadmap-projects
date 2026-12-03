# Task Tracker CLI

A small command-line tool to track what you need to do, what you are working on, and what you have done. Tasks are stored in a JSON file in the current directory.

Written in Python using only the standard library — no external packages.

## Requirements

- Python 3.9 or newer (`python3 --version` to check)

## Setup

```bash
git clone <your-repo-url> task-tracker
cd task-tracker
```

Run it directly:

```bash
python3 main.py <command> [arguments]
```

Or add an alias so you can type `task-cli` from anywhere (add the line to `~/.zshrc` or `~/.bashrc` to keep it):

```bash
alias task-cli="python3 /full/path/to/task-tracker/main.py"
```

The examples below use `task-cli`.

## Commands

| Command | What it does |
|---|---|
| `task-cli add "<description>"` | Add a new task (status `todo`) |
| `task-cli update <id> "<description>"` | Change a task's description |
| `task-cli delete <id>` | Delete a task |
| `task-cli mark-in-progress <id>` | Set a task's status to `in-progress` |
| `task-cli mark-done <id>` | Set a task's status to `done` |
| `task-cli list` | List all tasks |
| `task-cli list todo` | List tasks that are not started |
| `task-cli list in-progress` | List tasks in progress |
| `task-cli list done` | List finished tasks |

Put descriptions with spaces in quotes. Without quotes, `add Buy groceries` is two arguments and is rejected.

Running `task-cli` with no arguments prints the usage.

## Example

```text
$ task-cli add "Buy groceries"
Task added successfully (ID: 1)

$ task-cli add "Cook dinner"
Task added successfully (ID: 2)

$ task-cli update 1 "Buy groceries and milk"
Task 1 updated.

$ task-cli mark-in-progress 1
Task 1 marked as in-progress.

$ task-cli mark-done 2
Task 2 marked as done.

$ task-cli list
Task ID: 1, Description: Buy groceries and milk, Status: in-progress, Created At: 2026-12-02 17:58:41, Updated At: 2026-12-02 17:58:42
Task ID: 2, Description: Cook dinner, Status: done, Created At: 2026-12-02 17:58:41, Updated At: 2026-12-02 17:58:42

$ task-cli list done
Task ID: 2, Description: Cook dinner, Status: done, Created At: 2026-12-02 17:58:41, Updated At: 2026-12-02 17:58:42

$ task-cli list todo
No tasks found.

$ task-cli delete 2
Task 2 deleted.
```

## Errors

Invalid input prints a one-line message starting with `Error:` and exits with status 1. Nothing is saved.

```text
$ task-cli delete 2
Error: Task 2 not found.

$ task-cli update abc "x"
Error: Invalid task ID: abc. Must be an integer.

$ task-cli list foo
Error: Invalid status: foo. Must be one of todo, in-progress, done.

$ task-cli add
Error: Wrong number of arguments. Usage: add "<description>"
```

An empty description (`add "   "`) is also rejected.

## Data file

Tasks are saved to `tasks.json` in the directory you run the command from. The file is created automatically if it does not exist.

Each task has these properties:

| Property | Meaning |
|---|---|
| `id` | Unique number, assigned automatically |
| `description` | Short description of the task |
| `status` | `todo`, `in-progress` or `done` |
| `createdAt` | When the task was created (ISO 8601) |
| `updatedAt` | When the task was last changed (ISO 8601) |

Example `tasks.json`:

```json
[
    {
        "id": 1,
        "description": "Buy groceries and milk",
        "status": "in-progress",
        "createdAt": "2026-12-02T17:58:41.938808",
        "updatedAt": "2026-12-02T17:58:42.050210"
    }
]
```

New tasks get the highest existing ID plus one.

If `tasks.json` is not valid (for example, after a bad manual edit), every command stops with `Error: tasks.json is corrupt. Fix or remove it; nothing was changed.` The file is never overwritten in that case, so your tasks are not lost. Fix the JSON or move the file away to start fresh.

## Project structure

```text
main.py         Command-line entry point: parses arguments and prints results
task_board.py   TaskBoard: loads and saves tasks.json, adds/updates/deletes/lists tasks
task.py         Task: one task and its conversion to and from JSON
```
