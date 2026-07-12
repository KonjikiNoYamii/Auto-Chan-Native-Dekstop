import logging
import threading
import time
from datetime import datetime

from silica_assistant.database import add_user_fact, get_user_facts

logger = logging.getLogger(__name__)

ANALYZE_INTERVAL_SEC = 3600  # every 1 hour

WEEKDAYS = ["Minggu", "Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu"]

HOUR_LABELS = {
    (0, 5): "larut malam", (6, 8): "pagi", (9, 11): "siang",
    (12, 14): "siang", (15, 17): "sore", (18, 20): "malam", (21, 23): "malam",
}


def _hour_label(h: int) -> str:
    for (lo, hi), label in HOUR_LABELS.items():
        if lo <= h <= hi:
            return label
    return ""


class RitualRecognition:
    def __init__(self):
        self._running = False
        self._thread: threading.Thread | None = None
        self._last_rituals: set[str] = set()

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="ritual-recognition")
        self._thread.start()
        logger.info("[RITUAL] Ritual recognition started")

    def stop(self):
        self._running = False

    def _run(self):
        while self._running:
            try:
                self._detect()
            except Exception as e:
                logger.debug("[RITUAL] detect error: %s", e)
            time.sleep(ANALYZE_INTERVAL_SEC)

    def _detect(self):
        from silica_assistant.database import get_db
        conn = get_db()

        rows = conn.execute("""
            SELECT app, start_time
            FROM window_activity
            WHERE start_time >= datetime('now', '-14 days')
              AND duration_sec > 0
            ORDER BY start_time
        """).fetchall()

        if not rows or len(rows) < 10:
            return

        day_hour_app: dict[tuple[int, int, str], list[str]] = {}
        for r in rows:
            app = r["app"]
            ts = r["start_time"]
            try:
                dt = datetime.strptime(ts.split(".")[0], "%Y-%m-%d %H:%M:%S")
                dow = dt.weekday()
                # Sunday = 0 → shift so Monday = 0
                dow = (dow + 1) % 7
                h = dt.hour
                key = (dow, h, app)
                date_key = ts.split(" ")[0]
                if key not in day_hour_app:
                    day_hour_app[key] = []
                if date_key not in day_hour_app[key]:
                    day_hour_app[key].append(date_key)
            except (ValueError, IndexError):
                continue

        rituals = []
        for (dow, hour, app), dates in day_hour_app.items():
            if len(dates) >= 2:
                ritual = {
                    "day": WEEKDAYS[dow],
                    "hour": hour,
                    "app": app,
                    "count": len(dates),
                }
                rituals.append(ritual)

        if not rituals:
            return

        # Pick top 3 most frequent rituals
        rituals.sort(key=lambda r: -r["count"])
        current = set()

        for r in rituals[:3]:
            label = _hour_label(r["hour"])
            desc = f"Setiap {r['day']} {label} ({r['hour']}:00) buka {r['app']}"
            key = f"ritual_{r['day'].lower()}_{r['hour']}"
            add_user_fact(key, desc, "ritual")
            current.add(key)
            logger.info("[RITUAL] %s", desc)

        # Clean up old rituals not seen anymore
        existing = {f["key"] for f in get_user_facts() if f["key"].startswith("ritual_")}
        stale = existing - current
        if stale:
            conn2 = get_db()
            for key in stale:
                conn2.execute("DELETE FROM user_facts WHERE key = ?", (key,))
            conn2.commit()

    def get_ritual_context(self) -> str:
        from silica_assistant.database import get_user_facts
        rituals = [f for f in get_user_facts() if f["key"].startswith("ritual_")]
        if not rituals:
            return ""
        parts = ["[KEBIASAAN USER]"]
        for r in rituals[:5]:
            parts.append(f"- {r['value']}")
        return "\n".join(parts)
