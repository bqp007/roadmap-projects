from __future__ import annotations

from datetime import datetime

VALID_STATUSES = ("todo", "in-progress", "done")

class Task:
    def __init__(self, task_id: int, task_description: str):
        self.id = task_id
        self.description = task_description
        self.status = "todo"
        now = datetime.now()
        self.createdAt = now
        self.updatedAt = now
    
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "description": self.description,
            "status": self.status,
            "createdAt": self.createdAt.isoformat(),
            "updatedAt": self.updatedAt.isoformat()
        }
        
    @classmethod
    def from_dict(cls, data: dict) -> Task:
        
        task = cls(
            task_id=int(data["id"]), 
            task_description=data["description"]
        )
        task.status = data["status"]
        task.createdAt = datetime.fromisoformat(data["createdAt"])
        task.updatedAt = datetime.fromisoformat(data["updatedAt"])
        
        return task
    
    
    def update(self, description: str | None = None, status: str | None = None):
        if description is not None:
            self.description = description
        if status is not None:
            self.status = status
        self.updatedAt = datetime.now()