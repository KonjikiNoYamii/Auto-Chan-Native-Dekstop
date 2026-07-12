import logging
import threading
import time
from dataclasses import dataclass
from typing import Callable

from silica_assistant.database import log_window_activity, get_active_session

logger = logging.getLogger(__name__)

POLL_INTERVAL_SEC = 5
SESSION_MIN_DURATION = 30


@dataclass
class WindowInfo:
    app: str
    title: str


class WindowTracker:
    def __init__(self, get_window_fn: Callable[[], dict] | None = None):
        self._get_window_fn = get_window_fn
        self._running = False
        self._thread: threading.Thread | None = None
        self._current: WindowInfo | None = None
        self._since_last_change: float = 0.0

    def set_get_window_fn(self, fn: Callable[[], dict]):
        self._get_window_fn = fn

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="window-tracker")
        self._thread.start()
        logger.info("[TRACKER] Window tracker started")

    def stop(self):
        self._running = False

    @property
    def current_app(self) -> str:
        return self._current.app if self._current else ""

    @property
    def current_title(self) -> str:
        return self._current.title if self._current else ""

    @property
    def since_last_change_minutes(self) -> float:
        return self._since_last_change / 60.0

    def _run(self):
        while self._running:
            try:
                self._poll()
            except Exception as e:
                logger.debug("[TRACKER] poll error: %s", e)
            time.sleep(POLL_INTERVAL_SEC)

    def _poll(self):
        if not self._get_window_fn:
            return
        info = self._get_window_fn()
        if not info:
            return
        app = info.get("app_class", info.get("app", "")) or "unknown"
        title = info.get("title", "")

        if self._current and self._current.app == app and self._current.title == title:
            self._since_last_change += POLL_INTERVAL_SEC
            return

        old = self._current
        self._current = WindowInfo(app=app, title=title)
        self._since_last_change = 0.0

        if old and self._since_last_change >= SESSION_MIN_DURATION:
            log_window_activity(old.app, old.title)

        log_window_activity(app, title)
