"""
ProactiveEngine - Decide when and what to say proactively.
Coordinates with drive system, habit tracker, and OS events to
determine when Yami should initiate conversation.
"""

import time
import logging
from typing import Optional, Callable

from silica_assistant.core.memory.habit_tracker import HabitTracker

logger = logging.getLogger(__name__)

COOLDOWN_PROACTIVE = 300
COOLDOWN_REMINDER = 600
COOLDOWN_GREET = 3600


class ProactiveEngine:
    """Decide when Yami should speak up proactively."""

    def __init__(self, habit_tracker: Optional[HabitTracker] = None,
                 bubble_callback: Optional[Callable[[str, str], None]] = None):
        self.habits = habit_tracker or HabitTracker()
        self._bubble = bubble_callback or (lambda text, style="default": None)
        self._last_proactive = 0.0
        self._last_reminder = 0.0
        self._last_greet = 0.0
        self._messages_sent_today = 0
        self._max_daily = 15

    def on_window_changed(self, old_title: str, new_title: str):
        """React to window focus change."""
        now = time.time()
        if now - self._last_proactive < COOLDOWN_PROACTIVE:
            return
        if self._messages_sent_today >= self._max_daily:
            return
        self.habits.track_app_usage(new_title)

    def on_idle(self, idle_seconds: int):
        """React to user being idle."""
        now = time.time()
        if now - self._last_proactive < COOLDOWN_PROACTIVE:
            return
        if self._messages_sent_today >= self._max_daily:
            return
        if idle_seconds >= 300:
            msg = self._generate_idle_message(idle_seconds)
            if msg:
                self._send_proactive(msg)

    def on_schedule_tick(self, period: str):
        """React to time-of-day changes."""
        now = time.time()
        if now - self._last_greet < COOLDOWN_GREET:
            return
        if self._messages_sent_today >= self._max_daily:
            return
        msg = self._generate_schedule_message(period)
        if msg:
            self._send_proactive(msg, is_greet=True)

    def on_file_downloaded(self, filepath: str):
        """React to file download."""
        now = time.time()
        if now - self._last_proactive < COOLDOWN_PROACTIVE:
            return
        import os
        filename = os.path.basename(filepath)
        size_mb = os.path.getsize(filepath) / (1024 * 1024) if os.path.exists(filepath) else 0
        if size_mb > 100:
            self._send_proactive(f"Wah, download {filename} udah selesai! ({size_mb:.0f} MB)")

    def on_automation_complete(self, name: str, success: bool):
        """React to automation completion."""
        pass

    def on_command_executed(self, command_type: str):
        """Track command usage."""
        self.habits.track_command(command_type)
        self.habits.track_time_of_day(command_type)

    def on_process_started(self, process_name: str):
        """React to new process."""
        pass

    def on_process_stopped(self, process_name: str):
        """React to process stopping."""
        pass

    def check_proactive(self, context: Optional[dict] = None) -> Optional[str]:
        """Check if there's a proactive message to send. Returns message or None."""
        now = time.time()
        if now - self._last_proactive < COOLDOWN_PROACTIVE:
            return None
        if self._messages_sent_today >= self._max_daily:
            return None
        msg = self._analyze_and_suggest(context)
        if msg:
            self._send_proactive(msg)
            return msg
        return None

    def _analyze_and_suggest(self, context: Optional[dict] = None) -> Optional[str]:
        """Analyze context and suggest a proactive message."""
        if not context:
            return None
        idle = context.get("idle_seconds", 0)
        if idle > 600:
            return self._generate_idle_message(idle)
        predicted = self.habits.predict_usual_app()
        if predicted:
            return f"Biasanya jam segini kamu buka {predicted}. Mau dibuka?"
        return None

    def _generate_idle_message(self, idle_seconds: int) -> str:
        if idle_seconds < 600:
            return None
        if idle_seconds < 900:
            return "Hmm, kamu lagi ngapain? Kok diem aja..."
        if idle_seconds < 1800:
            return "Udah lama tuh. Perlu bantuan apa-apa?"
        return "Kamu masih ada? Kalau butuh sesuatu, bilang aja ya~"

    def _generate_schedule_message(self, period: str) -> str:
        messages = {
            "morning": "Selamat pagi! Semangat hari ini ya~",
            "afternoon": "Udah siang, jangan lupa istirahat ya",
            "evening": "Malam-malam kerja terus, jaga kesehatan ya",
            "night": "Udah malem lho, tidur yang cukup ya",
        }
        return messages.get(period)

    def _send_proactive(self, message: str, is_greet: bool = False):
        now = time.time()
        self._last_proactive = now
        if is_greet:
            self._last_greet = now
        self._messages_sent_today += 1
        self._bubble(message, "awareness")
        logger.info(f"[Proactive] {message}")

    def reset_daily_count(self):
        self._messages_sent_today = 0

    def get_stats(self) -> dict:
        return {
            "messages_today": self._messages_sent_today,
            "max_daily": self._max_daily,
            "last_proactive": self._last_proactive,
        }
