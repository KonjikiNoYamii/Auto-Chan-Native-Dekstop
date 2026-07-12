import logging
import threading
import time

from silica_assistant.core.tracker.activity_analyzer import ActivityAnalyzer

logger = logging.getLogger(__name__)

MONOLOGUE_INTERVAL_SEC = 150  # 2.5 min
MIN_SILENCE_BEFORE_MONOLOGUE = 60
COOLDOWN_BETWEEN_SHARE = 120


class InnerMonologue:
    def __init__(self, get_window_title_fn=None, get_active_app_fn=None):
        self._running = False
        self._thread: threading.Thread | None = None
        self._get_title = get_window_title_fn or (lambda: "")
        self._get_app = get_active_app_fn or (lambda: "")
        self._last_thought_time = 0.0
        self._last_share_time = 0.0
        self._last_thought = ""
        self._analyzer = ActivityAnalyzer()

    def set_window_fn(self, title_fn, app_fn):
        self._get_title = title_fn
        self._get_app = app_fn

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="inner-monologue")
        self._thread.start()
        logger.info("[MONOLOGUE] Started")

    def stop(self):
        self._running = False

    def get_share_candidate(self) -> str | None:
        now = time.time()
        if now - self._last_share_time < COOLDOWN_BETWEEN_SHARE:
            return None
        if now - self._last_thought_time > 30:
            return None
        return self._last_thought if self._last_thought else None

    def _run(self):
        while self._running:
            try:
                self._think()
            except Exception as e:
                logger.debug("[MONOLOGUE] think error: %s", e)
            time.sleep(MONOLOGUE_INTERVAL_SEC)

    def _think(self):
        app = self._get_app()
        title = self._get_title()

        if not app:
            return

        self._last_thought_time = time.time()

        activity = ""
        try:
            activity = self._analyzer.get_activity_context()
        except Exception:
            pass

        thought = self._generate_thought(app, title, activity)
        if thought:
            self._last_thought = thought
            logger.debug("[MONOLOGUE] %s", thought)

    def _generate_thought(self, app: str, title: str, activity: str) -> str | None:
        parts = []
        parts.append(f"User lagi pakai {app}")

        if title:
            parts.append(f"Judul: {title}")

        if activity:
            parts.append(f"\nAktivitas:\n{activity}")

        now = time.localtime()
        hour = now.tm_hour
        if hour >= 23 or hour < 5:
            parts.append("Waktu udah larut.")
        elif hour >= 18:
            parts.append("Sudah sore/malam.")
        elif hour < 10:
            parts.append("Masih pagi.")

        self._last_thought = "; ".join(parts)
        return self._last_thought
