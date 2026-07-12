import logging
import threading
import time
from datetime import datetime

from silica_assistant.database import get_window_activity_since, add_user_fact, get_user_facts

logger = logging.getLogger(__name__)

ANALYZE_INTERVAL_SEC = 900  # every 15 min

MEAL_HOURS = {7, 8, 12, 13, 18, 19}


class TheoryOfMind:
    def __init__(self):
        self._running = False
        self._thread: threading.Thread | None = None
        self._last_deductions: dict[str, str] = {}

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True, name="theory-of-mind")
        self._thread.start()
        logger.info("[TOM] Theory of Mind started")

    def stop(self):
        self._running = False

    def _run(self):
        while self._running:
            try:
                self._deduce()
            except Exception as e:
                logger.debug("[TOM] deduce error: %s", e)
            time.sleep(ANALYZE_INTERVAL_SEC)

    def _deduce(self):
        now = datetime.now()
        hour = now.hour

        facts = {f["key"]: f["value"] for f in get_user_facts()}

        activity_rows = get_window_activity_since(3)
        recent = [dict(r) for r in activity_rows] if activity_rows else []

        total_min_last_3h = sum(r.get("duration_sec", 0) for r in recent) // 60
        if total_min_last_3h < 5:
            return

        self._deduce_sleep(hour, recent, facts)
        self._deduce_meal(hour, recent, facts)
        self._deduce_break(hour, recent, facts)
        self._deduce_away(recent)

    def _save(self, key: str, value: str):
        if self._last_deductions.get(key) != value:
            self._last_deductions[key] = value
            add_user_fact(key, value, "state")
            logger.info("[TOM] deduksi: %s = %s", key, value)

    def _deduce_sleep(self, hour: int, recent: list[dict], facts: dict):
        late_game = any(
            r.get("app", "").lower() in ("steam", "dota2", "csgo", "genshin", "minecraft", "osu")
            and r.get("duration_sec", 0) > 600
            for r in recent
        )
        late_entertainment = any(
            r.get("app", "").lower() in ("vlc", "mpv", "netflix", "youtube", "spotify")
            and r.get("duration_sec", 0) > 600
            for r in recent
        )

        if hour >= 23 or hour < 5:
            if late_game:
                self._save("kondisi_tidur", "begadang main game")
            elif late_entertainment:
                self._save("kondisi_tidur", "begadang nonton")
            else:
                self._save("kondisi_tidur", "masih begadang")
        elif hour < 7:
            self._save("kondisi_tidur", "bangun subuh")
        else:
            existing = facts.get("kondisi_tidur", "")
            if existing and existing != "normal":
                self._save("kondisi_tidur", "normal")

    def _deduce_meal(self, hour: int, recent: list[dict], facts: dict):
        if hour not in MEAL_HOURS:
            return

        productivity_sec = sum(
            r.get("duration_sec", 0) for r in recent
            if self._is_productivity(r.get("app", ""))
        )
        if productivity_sec > 3600:
            meal_name = {7: "sarapan", 8: "sarapan", 12: "makan siang", 13: "makan siang", 18: "makan malam", 19: "makan malam"}.get(hour, "makan")
            self._save("kondisi_makan", f"lupa {meal_name}")

    def _deduce_break(self, hour: int, recent: list[dict], facts: dict):
        browser_now = any(
            r.get("app", "").lower() in ("chrome", "firefox", "brave", "edge")
            for r in recent[:5]
        )
        last_productivity = False
        prod_streak_min = 0
        for r in recent:
            app = r.get("app", "").lower()
            sec = r.get("duration_sec", 0)
            if self._is_productivity(app):
                last_productivity = True
                prod_streak_min += sec // 60
            elif last_productivity:
                break

        if browser_now and prod_streak_min > 120:
            self._save("kondisi_aktivitas", "lagi istirahat setelah kerja")
        elif prod_streak_min > 180:
            self._save("kondisi_aktivitas", "lagi fokus kerja keras")
        else:
            existing = facts.get("kondisi_aktivitas", "")
            if existing and "istirahat" in existing:
                self._save("kondisi_aktivitas", "aktif")

    def _deduce_away(self, recent: list[dict]):
        if len(recent) < 2:
            return
        last_session = recent[0]
        idle_min = last_session.get("duration_sec", 0) // 60
        if idle_min > 30:
            self._save("kondisi_user", "mungkin lagi away")

    def _is_productivity(self, app: str) -> bool:
        app_lower = app.lower().strip()
        prod = {"code", "code-oss", "terminal", "gnome-terminal", "kitty", "alacritty",
                "sublime_text", "atom", "idea", "pycharm", "webstorm", "clion",
                "android-studio", "vim", "nvim", "emacs", "slack", "discord", "teams",
                "zoom", "libreoffice", "word", "excel", "notion", "obsidian", "marktext"}
        return app_lower in prod or any(kw in app_lower for kw in ("terminal", "console", "bash", "zsh"))

    def get_theory_context(self) -> str:
        facts = {f["key"]: f["value"] for f in get_user_facts()}
        parts = []
        for key in ("kondisi_tidur", "kondisi_makan", "kondisi_aktivitas", "kondisi_user"):
            val = facts.get(key)
            if val:
                parts.append(f"- {key}: {val}")
        if parts:
            return "[TEORI TENTANG USER]\n" + "\n".join(parts)
        return ""
