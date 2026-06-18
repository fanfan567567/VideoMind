"""
File operations: move, copy, symlink.

All operations are logged so they can be previewed and undone.
"""

import os
import shutil
import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Literal, Tuple


@dataclass
class FileAction:
    action_type: Literal["move", "copy", "symlink", "delete"]
    source: str
    destination: str = ""
    completed: bool = False
    error: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())


class ActionLogger:
    """Records all file actions for preview and undo support."""

    def __init__(self):
        self.actions: List[FileAction] = []
        self._undo_stack: List[FileAction] = []

    def plan(self, action_type: str, source: str, destination: str = "") -> FileAction:
        """Add a planned action (not executed yet)."""
        action = FileAction(action_type=action_type, source=source, destination=destination)
        self.actions.append(action)
        return action

    def execute(self, action: FileAction) -> bool:
        """Execute a planned action and record undo info."""
        try:
            if action.action_type == "move":
                os.makedirs(os.path.dirname(action.destination), exist_ok=True)
                shutil.move(action.source, action.destination)
                # Record undo: move back
                undo = FileAction(
                    action_type="move",
                    source=action.destination,
                    destination=action.source,
                )
            elif action.action_type == "copy":
                os.makedirs(os.path.dirname(action.destination), exist_ok=True)
                shutil.copy2(action.source, action.destination)
                undo = FileAction(
                    action_type="delete",
                    source=action.destination,
                )
            elif action.action_type == "symlink":
                os.makedirs(os.path.dirname(action.destination), exist_ok=True)
                if os.path.exists(action.destination):
                    os.remove(action.destination)
                os.symlink(action.source, action.destination)
                undo = FileAction(
                    action_type="delete",
                    source=action.destination,
                )
            elif action.action_type == "delete":
                os.remove(action.source)
                undo = None  # Can't undo deletes
            else:
                action.error = f"Unknown action type: {action.action_type}"
                return False

            action.completed = True
            if undo:
                self._undo_stack.append(undo)
            return True
        except Exception as e:
            action.error = str(e)
            return False

    def execute_all(self) -> Tuple[int, int]:
        """Execute all planned actions. Returns (success_count, fail_count)."""
        ok, fail = 0, 0
        for action in self.actions:
            if action.completed:
                continue
            if self.execute(action):
                ok += 1
            else:
                fail += 1
        return ok, fail

    def undo_last(self) -> bool:
        """Undo the most recent executed action."""
        if not self._undo_stack:
            return False
        undo = self._undo_stack.pop()
        return self.execute(undo)

    def preview(self) -> List[str]:
        """Return human-readable preview lines."""
        lines = []
        for a in self.actions:
            icon = "✓" if a.completed else "○"
            if a.action_type == "move":
                lines.append(f"  {icon} 移动: {os.path.basename(a.source)} → {a.destination}")
            elif a.action_type == "copy":
                lines.append(f"  {icon} 复制: {os.path.basename(a.source)} → {a.destination}")
            elif a.action_type == "symlink":
                lines.append(f"  {icon} 链接: {os.path.basename(a.source)} → {a.destination}")
            elif a.action_type == "delete":
                lines.append(f"  {icon} 删除: {os.path.basename(a.source)}")
        return lines

    def save_log(self, path: str):
        """Save action log to JSON file."""
        data = {
            "timestamp": datetime.now().isoformat(),
            "actions": [
                {
                    "type": a.action_type,
                    "source": a.source,
                    "destination": a.destination,
                    "completed": a.completed,
                    "error": a.error,
                    "time": a.timestamp,
                }
                for a in self.actions
            ],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
