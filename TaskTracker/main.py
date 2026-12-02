import sys

from task_board import TaskBoard


USAGE = """usage:
    task-cli add "<description>"
    task-cli update <id> "<description>"
    task-cli delete <id>
    task-cli mark-in-progress <id>
    task-cli mark-done <id>
    task-cli list [todo|in-progress|done]
"""

def parse_id(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        raise ValueError(f"Invalid task ID: {text}. Must be an integer.")


def expect_args(args: list, count: int, usage_line: str):
    if len(args) != count:
        raise ValueError(f"Wrong number of arguments. Usage: {usage_line}")


def print_task(task):
    created_at = task.createdAt.strftime("%Y-%m-%d %H:%M:%S")
    updated_at = task.updatedAt.strftime("%Y-%m-%d %H:%M:%S")
    print(f"Task ID: {task.id}, Description: {task.description}, Status: {task.status}, Created At: {created_at}, Updated At: {updated_at}")


def main(argv):
    if not argv:
        print(USAGE)
        return 1

    cmd, args = argv[0], argv[1:]

    try:
        board = TaskBoard()
        
        if cmd == "add":
            expect_args(args, 1, 'add "<description>"')
            task_id = board.add_task(args[0])
            print(f"Task added successfully (ID: {task_id})")
        
        elif cmd == "update":
            expect_args(args, 2, 'update <id> "<description>"')
            task_id = parse_id(args[0])
            board.update_task(task_id, new_description=args[1])
            print(f"Task {task_id} updated.")
        
        elif cmd == "delete":
            expect_args(args, 1, "delete <id>")
            task_id = parse_id(args[0])
            board.delete_task(task_id)
            print(f"Task {task_id} deleted.")
        
        elif cmd in ("mark-in-progress", "mark-done"):
            expect_args(args, 1, f"{cmd} <id>")
            task_id = parse_id(args[0])
            status = "in-progress" if cmd == "mark-in-progress" else "done"
            board.mark_task_status(task_id, status)
            print(f"Task {task_id} marked as {status}.")
            
        elif cmd == "list":
            if len(args) > 1:
                raise ValueError("Usage: task-cli list [todo|in-progress|done]")
            tasks = board.list_tasks(args[0] if args else None)
            if not tasks:
                print("No tasks found.")
            for task in tasks:
                print_task(task)
                
        else:
            print(f"Unknown command: {cmd}")
            print(USAGE)
            return 1
        
    except (KeyError, ValueError, OSError) as e:
        print(f"Error: {e.args[0] if isinstance(e, KeyError) else e}")
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))