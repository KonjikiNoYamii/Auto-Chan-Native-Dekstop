import logging
import threading
import time

from silica_assistant.database import cleanup_old_facts

logger = logging.getLogger(__name__)

CLEANUP_INTERVAL_SEC = 86400  # once per day


class ForgettingCurve:
    def __init__(self):
        self._running = False
        self._thread: threading.Thread | None = None

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="forgetting-curve")
        self._thread.start()
        logger.info("[FORGET] Forgetting curve started")

    def stop(self):
        self._running = False

    def _run(self):
        while self._running:
            try:
                cleanup_old_facts(30)
            except Exception as e:
                logger.debug("[FORGET] cleanup error: %s", e)
            time.sleep(CLEANUP_INTERVAL_SEC)
