"""
CommandHistoryManager - Stores a history of executed commands.
Ported from Kotlin com.silica.assistant.core.CommandHistoryManager
"""

from silica_assistant.model.command_log import CommandLog


class CommandHistoryManager:
    """Manages an in-memory list of command history entries."""

    def __init__(self):
        self.logs: list[CommandLog] = []

    def add(self, command: str):
        """Add a command log entry at the beginning of the list."""
        self.logs.insert(0, CommandLog.now(command))

    def clear(self):
        """Clear all command history."""
        self.logs.clear()

    @property
    def recent(self) -> list[CommandLog]:
        """Return all logs."""
        return self.logs
