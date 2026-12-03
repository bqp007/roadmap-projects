from __future__ import annotations

import json

from task import VALID_STATUSES, Task


class TaskBoard: 
    def __init__(self, path ="tasks.json"):
        self.path = path
        self.tasks = {}
        self._load()
    
    def _load(self):
        try:
            with open(self.path, "r") as f:
                text = f.read().strip()
        except FileNotFoundError:
            self._save()
            return
                
        if not text:
            return
        
        try:
            data = json.loads(text)
            tasks = [Task.from_dict(item) for item in data]
            
        except (ValueError, KeyError, TypeError):
            raise ValueError(f"{self.path} is corrupt. Fix or remove it; nothing was changed.")

        self.tasks = {task.id: task for task in tasks}


    def _save(self):
        with open(self.path, "w") as f:
            json.dump([task.to_dict() for task in self.tasks.values()], f, indent=4)

    
    def _get_task(self, task_id: int) -> Task:
        if task_id not in self.tasks:
            raise KeyError(f"Task {task_id} not found.")
        
        return self.tasks[task_id]
    
    
    def add_task(self, description: str):
        if not description.strip():
            raise ValueError("Task description cannot be empty.")
        
        task_id = max(self.tasks.keys(), default=0) + 1
        self.tasks[task_id] = Task(task_id=task_id, task_description=description)
        self._save()
        return task_id
        
    
    def update_task(self, task_id: int, new_description: str | None = None, new_status: str | None = None):
        task = self._get_task(task_id)
        if new_description is None and new_status is None:
            raise ValueError("Nothing to update.")
        if new_description is not None and not new_description.strip():
            raise ValueError("Task description cannot be empty.")
        if new_status is not None and new_status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {new_status}. Must be one of {', '.join(VALID_STATUSES)}.")
        
        task.update(description=new_description, status=new_status)
        self._save()
            
    
    def delete_task(self, task_id: int):
        self._get_task(task_id)
        del self.tasks[task_id]
        self._save()
    
    
    def mark_task_status(self, task_id: int, status: str):
        self.update_task(task_id, new_status=status)
        
    
    def list_tasks(self, status: str | None = None):
        if status is not None and status not in VALID_STATUSES: 
            raise ValueError(f"Invalid status: {status}. Must be one of {', '.join(VALID_STATUSES)}.")

        return [task for task in self.tasks.values() if status is None or task.status == status]