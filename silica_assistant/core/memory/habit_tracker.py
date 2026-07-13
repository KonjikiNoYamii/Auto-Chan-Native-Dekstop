"""
HabitTracker - Track and analyze user behavior patterns.
Records app usage, command patterns, and time-based habits.
"""

import time
import logging
from typing import Optional

from silica_assistant.database import track_habit, get_habits, get_habit_summary

logger = logging.getLogger(__name__)


class HabitTracker:
    """Track user behavior patterns and generate summaries."""

    def __init__(self):
        self._last_app = ""
        self._last_app_time = 0.0
        self._app_durations: dict[str, float] = {}

    def track_app_usage(self, app_name: str):
        """Track which app the user is focusing on."""
        if not app_name or app_name == self._last_app:
            return
        now = time.time()
        if self._last_app and self._last_app_time > 0:
            duration = now - self._last_app_time
            if duration > 5:
                key = self._last_app[:50]
                track_habit("app_usage", key, f'{{"duration":{int(duration)}}}')
        self._last_app = app_name
        self._last_app_time = now

    def track_command(self, command_type: str, raw_text: str = ""):
        """Track a command the user issued."""
        track_habit("command", command_type, f'{{"text":"{raw_text[:100]}"}}')

    def track_voice_command(self, text: str):
        """Track a voice command."""
        track_habit("voice", text[:50])

    def track_automation(self, name: str, success: bool):
        """Track automation execution."""
        status = "success" if success else "failed"
        track_habit("automation", name, f'{{"status":"{status}"}}')

    def track_time_of_day(self, activity: str):
        """Track an activity with time context."""
        hour = time.localtime().tm_hour
        period = "morning" if hour < 12 else "afternoon" if hour < 17 else "evening" if hour < 21 else "night"
        track_habit("time_pattern", f"{period}_{activity}")

    def get_summary(self) -> str:
        """Get human-readable habit summary for LLM context."""
        return get_habit_summary()

    def get_top_apps(self, limit: int = 5) -> list[dict]:
        """Get most used apps."""
        return get_habits("app_usage", min_frequency=2)[:limit]

    def get_top_commands(self, limit: int = 5) -> list[dict]:
        """Get most used commands."""
        return get_habits("command", min_frequency=2)[:limit]

    def predict_usual_app(self, hour: Optional[int] = None) -> Optional[str]:
        """Predict what app user usually opens at this time."""
        if hour is None:
            hour = time.localtime().tm_hour
        habits = get_habits("app_usage", min_frequency=3)
        for h in habits:
            avg_h = h.get("avg_hour", 12)
            if abs(avg_h - hour) <= 1.5:
                return h["habit_key"]
        return None

    def predict_usual_command(self, hour: Optional[int] = None) -> Optional[str]:
        """Predict what command user usually runs at this time."""
        if hour is None:
            hour = time.localtime().tm_hour
        habits = get_habits("command", min_frequency=3)
        for h in habits:
            avg_h = h.get("avg_hour", 12)
            if abs(avg_h - hour) <= 1.5:
                return h["habit_key"]
        return None
