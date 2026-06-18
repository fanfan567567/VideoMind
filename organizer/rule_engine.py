"""
Rule engine that applies organization templates to analyzed videos.
"""

from typing import List, Tuple

from engine.scanner import VideoFile
from organizer.actions import ActionLogger
from organizer.templates import TEMPLATES


class RuleEngine:
    """Applies organization rules to analyzed videos."""

    def __init__(self, base_dir: str = ""):
        self.base_dir = base_dir
        self.logger = ActionLogger()

    def set_base_dir(self, base_dir: str):
        self.base_dir = base_dir

    def apply(self, videos: List[VideoFile], rules: List[str],
              dry_run: bool = True) -> ActionLogger:
        """Apply the given rule set to videos.

        Args:
            videos: Analyzed VideoFile list.
            rules: List of template keys (e.g., ["category", "resolution"]).
            dry_run: If True, plan actions without executing.

        Returns:
            ActionLogger with all planned/completed actions.
        """
        self.logger = ActionLogger()

        if not self.base_dir:
            return self.logger

        for rule_key in rules:
            template = TEMPLATES.get(rule_key)
            if template is None:
                continue
            template["func"](videos, self.base_dir, self.logger, dry_run)

        if not dry_run:
            self.logger.execute_all()

        return self.logger

    def execute(self) -> Tuple[int, int]:
        """Execute planned actions. Returns (ok, fail)."""
        return self.logger.execute_all()

    def preview(self) -> List[str]:
        """Get human-readable preview of planned actions."""
        return self.logger.preview()

    def undo_all(self):
        """Undo all executed actions (LIFO order)."""
        while self.logger.undo_last():
            pass
